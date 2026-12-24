import json
import multiprocessing
import os
from datetime import datetime, timezone

import pytest

from ettle.model import Event
from ettle.store.jsonl import JsonlStore, _locked


def ev(obj, ts, **data):
    return Event(
        ts=datetime(2027, 1, 1, ts, tzinfo=timezone.utc),
        project="p",
        op="upsert",
        kind="hazard",
        object_id=obj,
        data=data,
    ).with_id()


def test_append_is_idempotent_and_sorted(tmp_path):
    s = JsonlStore(tmp_path)
    a, b = ev("H1", 2, status="open"), ev("H1", 1, severity="high")
    assert len(s.append_events([a, b])) == 2
    assert len(s.append_events([a])) == 0
    assert [e.id for e in s.events()] == [b.id, a.id]


def test_torn_line_is_skipped_and_reported(tmp_path):
    s = JsonlStore(tmp_path)
    s.append_events([ev("H1", 1, status="open")])
    with open(s.path("events"), "a") as f:
        f.write('{"id": "ev-torn", "ts": ')
    assert len(s.events()) == 1
    assert any("malformed" in p for p in s.problems)


def _append_jsonl(directory, writer, ready, start, done):
    store = JsonlStore(directory)
    ready.set()
    if not start.wait(20):
        raise RuntimeError("writer start timed out")
    for i in range(8):
        store.append("events", [{"id": f"{writer}-{i}", "payload": writer * 40000}])
    done.set()


def _finish_processes(processes):
    for process in processes:
        process.join(timeout=20)
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)


def test_concurrent_appends_are_whole_lines(tmp_path):
    ctx = multiprocessing.get_context("spawn")
    start = ctx.Event()
    processes = []
    try:
        for writer in ("a", "b"):
            ready, done = ctx.Event(), ctx.Event()
            process = ctx.Process(target=_append_jsonl, args=(tmp_path, writer, ready, start, done))
            process.start()
            processes.append(process)
            assert ready.wait(20)
        start.set()
    finally:
        _finish_processes(processes)
    assert all(process.exitcode == 0 for process in processes)
    lines = JsonlStore(tmp_path).path("events").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 16
    records = [json.loads(line) for line in lines]
    assert {rec["id"]: rec["payload"] for rec in records} == {
        f"{writer}-{i}": writer * 40000 for writer in ("a", "b") for i in range(8)
    }


def test_append_waits_for_existing_lock(tmp_path):
    ctx = multiprocessing.get_context("spawn")
    ready, start, done = ctx.Event(), ctx.Event(), ctx.Event()
    process = ctx.Process(target=_append_jsonl, args=(tmp_path, "a", ready, start, done))
    process.start()
    try:
        assert ready.wait(20)
        with _locked(JsonlStore(tmp_path).path("events")):
            start.set()
            assert not done.wait(2), "writer completed while another process held the lock"
        assert done.wait(15), "writer did not proceed when lock was released"
    finally:
        _finish_processes([process])
    assert process.exitcode == 0


def _read_jsonl(directory, ready, start, done):
    ready.set()
    if not start.wait(20):
        raise RuntimeError("reader start timed out")
    records = JsonlStore(directory).read("events")
    assert records == [{"id": "first"}]
    done.set()


@pytest.mark.skipif(os.name != "nt", reason="Windows byte-range locks are mandatory")
def test_read_waits_for_existing_lock_on_windows(tmp_path):
    store = JsonlStore(tmp_path)
    store.append("events", [{"id": "first"}])
    ctx = multiprocessing.get_context("spawn")
    ready, start, done = ctx.Event(), ctx.Event(), ctx.Event()
    process = ctx.Process(target=_read_jsonl, args=(tmp_path, ready, start, done))
    process.start()
    try:
        assert ready.wait(20)
        with _locked(store.path("events")):
            start.set()
            assert not done.wait(2)
        assert done.wait(15)
    finally:
        _finish_processes([process])
    assert process.exitcode == 0
