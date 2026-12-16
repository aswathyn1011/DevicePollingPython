# C# vs Python: the same worker, two implementations

Both versions do the same thing: read poll messages from a bounded in-memory queue, pick a connector by
manufacturer, read only the capabilities that connector has, upsert one row per device (ignoring
out-of-order older polls), log and skip failures, and stop cleanly on cancellation.

## At a glance

| Concern | C# (.NET 8) | Python (3.9+) |
| --- | --- | --- |
| Capabilities | Interfaces, **nominal**: a class must declare `: IPowerReader` | `Protocol`s, **structural**: having the methods is enough; connectors don't inherit anything |
| Capability check | `connector is IBatteryLevelReader r` (type-safe, checks signatures) | `isinstance(connector, BatteryLevelReader)` with `@runtime_checkable` (checks method **names** only) |
| "Not supported" | `int?`, `double?`, `bool?` | `int \| None`, etc. |
| Value types | `record` | `@dataclass(frozen=True)` |
| Enum | `enum Manufacturer` (an int underneath; `(Manufacturer)999` compiles) | `class Manufacturer(str, Enum)`; unknown values are rejected at runtime |
| Wiring | DI container + Generic Host (`AddSingleton`, `AddHostedService`) | Plain constructor calls in `__main__.py`; no container |
| Queue | `Channel.CreateBounded(100)`, `Writer.Complete()`, `await foreach ReadAllAsync` | `asyncio.Queue(maxsize=100)`, a `None` **sentinel** to signal the end, a `while True: await queue.get()` loop |
| Background work | `BackgroundService.ExecuteAsync` | `asyncio.create_task(...)` |
| App lifetime | `IHostApplicationLifetime.StopApplication()` | The worker coroutine just returns; `main()` returns; `asyncio.run` exits |
| Cancellation | `CancellationToken` passed to every async call | No token: `task.cancel()` raises `CancelledError` at the current `await` |
| Time | `TimeProvider` | A `clock: Callable[[], datetime]` argument |
| Persistence | EF Core in-memory provider, `IDbContextFactory`, find then update then `SaveChanges` | stdlib `sqlite3` (`:memory:`), one `INSERT ... ON CONFLICT DO UPDATE ... WHERE` statement |
| Async DB | EF Core is truly async | `sqlite3` blocks, so calls go through `asyncio.to_thread` |
| Logging | `ILogger<T>` message templates | `logging.getLogger(__name__)` with `%s` arguments |
| Tests | xUnit, `[Theory]/[InlineData]`, `NullLogger` | pytest, `@pytest.mark.parametrize`, fixtures, pytest-asyncio |

## The differences that matter most

### 1. Nominal vs structural typing
In C#, `AcmeSolarConnector : IDeviceConnector, IPowerReader, IOnlineStatusReader` is a promise the
compiler holds you to. In Python, `AcmeSolarConnector` is just a class with `get_power_draw_watts` and
`is_online`; `isinstance(c, PowerReader)` is true because the method exists.

- **Gain:** the test doubles in `conftest.py` need no base classes or interface lists.
- **Cost:** the runtime check is shallow. A method named `is_online` that takes the wrong arguments or
  is not `async` still passes `isinstance`. Only a static type checker (mypy/pyright) catches it,
  and only if you run one. C# catches it at compile time, every time.

### 2. Cancellation: tokens vs exceptions
C# cancellation is **cooperative and explicit**: every method takes a `CancellationToken` and passes it on.
Forget to pass it, and that call cannot be cancelled.

Python cancellation is **injected**: `task.cancel()` raises `CancelledError` inside the task at whatever
`await` it is paused on. Nothing needs to be passed around, so the connector signatures are shorter.

The catch-and-continue logic lines up neatly:

```csharp
catch (Exception ex) when (ex is not OperationCanceledException || !stoppingToken.IsCancellationRequested)
```
```python
except Exception:   # CancelledError is a BaseException (since 3.8), so it is not caught here
```

Python's `except Exception` already skips shutdown, with no filter needed. Two Python rules to keep in mind:
- A coroutine that catches `CancelledError` should **re-raise** it (the worker does). In C#, the worker
  can `return` after catching `OperationCanceledException`.
- Cancellation does not reach inside a thread. If a task is cancelled while it is awaiting
  `asyncio.to_thread(...)`, the SQLite write in that thread still runs to the end.

### 3. Signalling "no more messages"
`ChannelWriter.Complete()` is part of the channel. Before Python 3.13 (`Queue.shutdown()`),
`asyncio.Queue` cannot be closed, so the producer puts `None` and the worker stops when it reads it.
A sentinel works but is a convention: if two workers shared the queue, you would need one `None` each.

### 4. Hosting and dependency injection
.NET gives you a host, a DI container, configuration and logging out of the box, and the worker is a
`BackgroundService`. Python's standard library has none of this. `asyncio.run(main())` is the host, and
`main()` builds the object graph by hand in about five lines. For a small service that is simpler and
easier to read. As a service grows, C#'s container pays for itself (lifetimes, scopes, swapping
implementations by configuration). In Python, people then reach for FastAPI's `Depends` or a library
such as `dependency-injector`, or keep wiring by hand.

### 5. Persistence and upsert
The C# repository does find, then insert or update, then save, with the stale check in C# code. That is
two round trips, and two concurrent polls of the same device could race (the C# README points this out).
The Python version does it in **one atomic SQL statement**:

```sql
INSERT ... ON CONFLICT (device_id) DO UPDATE SET ...
WHERE excluded.last_polled_at >= device_states.last_polled_at
```

This is the "production" upsert the C# README recommends. EF Core can do the same with raw SQL or a
library. The price on the Python side: hand-written SQL and hand mapping of rows (UUID ↔ text,
bool ↔ 0/1, datetime ↔ ISO text) that EF Core does for you.

### 6. Blocking I/O inside async code
In .NET, a blocking call on a thread-pool thread wastes a thread, but other work carries on.
In Python, asyncio runs everything on **one thread**, so a blocking call (like `sqlite3.execute`) stops
*every* coroutine until it finishes. That is why `persistence.py` wraps calls in `asyncio.to_thread`,
and why the shared connection needs `check_same_thread=False` plus a lock.
(An async driver such as `aiosqlite`, or SQLAlchemy's async engine, would remove the need.)

### 7. Fail-fast in small places
- `ToDictionary` throws on a duplicate manufacturer; a Python `dict` silently overwrites, so
  `ConnectorFactory` checks for it explicitly.
- `(Manufacturer)999` is legal C#, so C# needs the "unknown manufacturer" branch for bad casts.
  Python's `Manufacturer("Foo")` raises immediately, so the factory's error branch only covers
  "enum value exists, but no connector is registered", and the test checks that case instead.
- A naive `datetime` (one with no time zone) is a Python pitfall with no `DateTimeOffset` counterpart;
  the repository rejects it.

### 8. Concurrency model
Both process one message at a time. To scale out:
- **C#:** start N consumers on the same `Channel` (`SingleReader = false`); they run on the thread pool,
  so CPU-bound work runs in parallel.
- **Python:** start N `run_polling_worker` tasks on the same queue (and put N sentinels). They overlap
  only on I/O waits; CPU-bound work does not run in parallel because of the GIL (global interpreter lock).
  That is fine here, since polling is almost all network waiting.

## Size
Not counting blank lines and `#`/`//` comments, the Python source is about 416 lines and the C# source
about 318. Python saves lines on braces, `namespace`/`using`, constructor field assignments and DI
registrations, but spends more on the hand-written SQL and row mapping (EF Core does those for you) and on
docstrings, which the count includes.
