from collections import Counter
from threading import Lock


_lock = Lock()
_counters: Counter[tuple[str, tuple[tuple[str, str], ...]]] = Counter()


def _normalize_labels(labels: dict[str, str] | None) -> tuple[tuple[str, str], ...]:
    if not labels:
        return ()
    return tuple(sorted((str(key), str(value)) for key, value in labels.items()))


def increment_metric(name: str, labels: dict[str, str] | None = None, amount: int = 1) -> None:
    with _lock:
        _counters[(name, _normalize_labels(labels))] += amount


def reset_metrics() -> None:
    with _lock:
        _counters.clear()


def render_prometheus_metrics() -> str:
    lines = [
        "# HELP app_events_total Application events emitted by the API.",
        "# TYPE app_events_total counter",
    ]
    with _lock:
        items = sorted(_counters.items(), key=lambda item: (item[0][0], item[0][1]))

    for (name, labels), value in items:
        if labels:
            label_text = ",".join(f'{key}="{label}"' for key, label in labels)
            lines.append(f"{name}{{{label_text}}} {value}")
        else:
            lines.append(f"{name} {value}")

    return "\n".join(lines) + "\n"
