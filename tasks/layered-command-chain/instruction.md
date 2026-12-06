## Feature Request: `PriorityCommandCollection` with Source Ordering and Override Rules

### Motivation

`CommandCollection` merges commands from multiple source groups but provides no way to control which source wins when the same command name appears in more than one group. Users who compose CLIs from plugin groups or layered configurations need a deterministic, inspectable precedence mechanism.

### Public API

Add two new public names exported from the `click` package:

- **`CommandSourceEntry`** – a named-tuple-like object (or dataclass) with at least the public attributes `group` (the `Group` instance) and `priority` (the integer priority). Users receive instances of this type from `PriorityCommandCollection` introspection.
- **`PriorityCommandCollection`** – a subclass of `CommandCollection` that accepts sources with explicit integer priorities.

#### Construction

```python
collection = click.PriorityCommandCollection(name="cli", sources=[
    (group_a, 1),
    (group_b, 2),
])
```

The `sources` parameter accepts an iterable of `(Group, int)` tuples (priority pairs). Lower integer = higher priority (like CSS `z-index`). A plain `Group` without a priority tuple is **not** accepted in the constructor; all sources must carry an explicit priority.

#### `add_source(group, priority)`

Add a source after construction:

```python
collection.add_source(group_c, priority=0)
```

The `priority` parameter is required (no default).

#### `remove_source(group)`

Remove a previously registered source group. After removal the shadow map is recomputed.

```python
collection.remove_source(group_b)
```

Raises `ValueError` if the group is not registered.

#### `shadow_map` property

Returns a `dict` mapping each shadowed command name (`str`) to the winning `CommandSourceEntry`. A command is "shadowed" when it exists in more than one source and a lower-priority (higher integer) source loses.

```python
entries = cli.shadow_map  # {"cmd_name": CommandSourceEntry(group=..., priority=...)}
```

### Behaviour (Acceptance Criteria)

**Priority resolution**
- *Given* two sources both define command `"foo"`, *when* source A has priority 1 and source B has priority 2, *then* `get_command` returns the command from source A (lower integer wins).
- *Given* two sources both define `"foo"` with the **same** priority, *when* source A was registered before source B, *then* source A's command wins (first-registered wins on ties).
- *Given* command `"bar"` exists only in the lower-priority source, *when* `get_command(ctx, "bar")` is called, *then* it is still returned (lower-priority-only commands are reachable).

**`list_commands`**
- Returns all command names across all sources, deduplicated by the same precedence rules, sorted alphabetically.

**`shadow_map`**
- Contains an entry for every command name that appears in more than one source; the value is the `CommandSourceEntry` of the **winning** source.
- After `remove_source` the map is recomputed and entries that are no longer contested disappear.

**`invoke` context**
- When a command is invoked through `PriorityCommandCollection`, the winning source group's `result_callback` fires (i.e. the command is invoked within its source group's context, not the collection's own context).

**Edge cases**
- `priority=0` is valid and beats any positive priority.
- Adding the same `Group` object twice at different priorities is allowed; the second registration is treated as a distinct entry.
- `remove_source` on a group not in the collection raises `ValueError`.

### Usage Examples

**Example 1 – basic priority**

```python
import click

@click.group()
def g1(): pass

@g1.command()
def hello(): click.echo("hello from g1")

@click.group()
def g2(): pass

@g2.command()
def hello(): click.echo("hello from g2")

@g2.command()
def world(): click.echo("world")

cli = click.PriorityCommandCollection(name="cli", sources=[(g1, 1), (g2, 2)])
# cli list_commands -> ["hello", "world"]
# cli get_command "hello" -> g1's hello (priority 1 wins over 2)
# cli shadow_map -> {"hello": CommandSourceEntry(group=g1, priority=1)}
```

**Example 2 – remove_source recomputes shadow_map**

```python
cli.remove_source(g1)
# cli shadow_map -> {}  (no more contest)
# cli get_command "hello" -> g2's hello
```

**Example 3 – priority=0 beats positive priorities**

```python
cli2 = click.PriorityCommandCollection(name="cli", sources=[(g2, 1), (g1, 0)])
# g1's hello wins because priority 0 < 1
```

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
