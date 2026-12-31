# Backend Plugins

GalPort separates **detection/planning** from **execution**. Execution is done by backend plugins in `galport/backends/`.

## Built-in backends

| Engine | Class | Route id | Stage | Build |
|---|---|---|---|---|
| Ren'Py | `RenPyBackend` | `renpy-official` | no | official `android_build` |
| NScripter | `NScripterBackend` | `onscripter-yuri` | OnscripterYuri data | no |
| KiriKiri | `KiriKiriBackend` | `krkr2-runtime` | Krkr2 data | no |
| Tyranor-supported 13 engines | `TyranorBackend` (instances registered per engine) | `tyranor-next` | Tyranor data package | no |

`TyranorBackend` is registered once per engine id (Artemis, Siglus, BGI,
CatSystem2, etc.). Its package keeps original exe/DLL and top-level txt because
some Tyranor engines use Winlator or external host modules.

Use `get_backend(engine)` to obtain one, and `all_backends()` to inspect the registry.

```python
from galport.backends import get_backend
from galport.detector import detect_game
from galport.planner import build_plan
from galport.shortcut import resolve_input
from galport.backends import BackendContext

resolved = resolve_input(r"E:\Games\MyGame")
detection = detect_game(resolved)
plan = build_plan(resolved, detection)
backend = get_backend(detection.engine)
context = BackendContext(resolved, detection, plan)

result = backend.prepare(context, r"E:\port-out", rights_ok=True)
print(result.game_dir)
```

## Backend contract

```python
class Backend(ABC):
    engine: str
    route_id: str
    display_name: str
    can_stage: bool
    can_build: bool

    def prepare(context: BackendContext, output_root, *, name=None, rights_ok=False, zip_output=False) -> StageResult: ...
    def build(context: BackendContext, options: BuildOptions) -> BuildResult: ...
```

`BackendContext` contains the resolved input, the detection result and the plan. Backends should not modify the source game.

`BuildOptions` currently carries:

- `output_dir`
- `renpy_sdk`
- `bundle`, `install`, `launch`
- `dry_run`
- `rights_ok`

`StageResult` and `BuildResult` are JSON-serializable models in `galport.models`. When `zip_output=True`, runtime backends also return `archive_path`, `archive_bytes` and `archive_sha256`, and write a `.sha256` sidecar next to the ZIP.

## Adding a backend

```python
from galport.backends import register_backend
from galport.backends.base import Backend, BackendContext


class MyEngineBackend(Backend):
    engine = "myengine"
    route_id = "myengine-runtime"
    display_name = "MyEngine"
    can_stage = True
    can_build = False

    def prepare(self, context: BackendContext, output_root, *, name=None, rights_ok=False):
        ...

    def build(self, context, options):
        raise NotImplementedError
```

Then register it once at import time:

```python
register_backend(MyEngineBackend())
```

The detector, planner and CLI do not need to change if the engine id and route id line up.

## Ren'Py backend details

`RenPyBackend.build` checks:

- the SDK root contains `renpy.exe` (Windows) or `renpy.sh` (other platforms)
- SDK has `launcher/` and `rapt/`
- project has `game/`
- project has `android.json` or `.android.json`
- by default, output is not inside the project

It then copies the project to a temporary directory and runs:

1. `renpy <project-copy> lint`
2. `renpy launcher android_build <project-copy> --destination <output> [--bundle] [--install] [--launch]`

Lint runs in default mode: warnings are written to the build log but do not
block packaging, so existing projects with advisory lint warnings can still be
built. The temporary copy is removed after the build. Ren'Py lint/build can generate
`.rpyc`, cache and build files; running on a copy keeps the source project
read-only. The build log is written to `galport-renpy-build.log` in the output
directory. New `.apk`/`.aab` files are hashed with SHA256.

`--dry-run` performs preflight and prints commands without executing anything;
the printed project path is the source project. A real build uses the temporary
copy.

## Safety rules

- No DRM or encryption bypass.
- No game download or upload.
- No automatic right grant; every stage/build path checks the rights acknowledgment.
- No source directory writes.
- A backend that cannot support an engine must fail clearly rather than guess.
