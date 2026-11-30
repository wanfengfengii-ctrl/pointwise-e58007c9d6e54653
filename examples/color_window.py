import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.demo import LocalMural, _expect


WALL = {
    "rows": 1, "cols": 2, "background": "white",
    "palette": ["white", "red", "blue", "green", "yellow"], "protected": [],
}
WINDOW = {
    "window_id": "borrow-top", "source_canvas_id": "S", "target_canvas_id": "T",
    "row": 0, "start_col": 0, "end_col": 2,
}


def request(mural, path, body=None, *, status=200, **query):
    method = "GET" if body is None else "POST"
    actual_status, result = mural.request(method, path, body, **query)
    _expect(actual_status, status, f"{method} {path}: {result}")
    return result


def draw(mural, wall, number, kind, col, color):
    field = "seed" if kind == "fill" else "cell"
    return request(mural, "/apply", {
        "canvas_id": wall, "operation_id": number,
        "edit": {"kind": kind, field: [0, col], "color": color},
    })


def undo(mural, wall, number, target):
    return request(mural, "/undo", {
        "canvas_id": wall, "operation_id": number, "target_id": target,
    })


def picture(mural, wall="T", **query):
    return request(mural, "/view", canvas_id=wall, **query)


def publish(mural, revision_id):
    return request(mural, "/publish", {"canvas_id": "T", "revision_id": revision_id})


def fetch(mural, edition):
    return request(mural, "/fetch", publication_id=edition["publication_id"])


def prepare(mural):
    for wall in ("S", "T"):
        request(mural, "/open", dict(WALL, canvas_id=wall))
    source = draw(mural, "S", "red-base", "fill", 0, "red")
    target = draw(mural, "T", "old-blue", "point", 0, "blue")
    _expect(picture(mural, "S")["pixels"], [["red", "red"]], "source before opening")
    _expect(picture(mural)["pixels"], [["blue", "white"]], "target before opening")
    return source, target, publish(mural, target["revision_id"])


def check_window(mural):
    source, target, old_edition = prepare(mural)
    before = picture(mural, "S"), picture(mural)
    request(mural, "/color-window", dict(WINDOW, end_col=3), status=400)
    _expect((picture(mural, "S"), picture(mural)), before, "invalid strip leaves heads intact")

    opened = request(mural, "/color-window", WINDOW)
    _expect(opened["window_id"], WINDOW["window_id"], "window number")
    _expect(opened["source_revision_id"], source["revision_id"], "initial source revision")
    policy = opened["layer_policy"]
    opening, covered, after_yellow = {
        "underlay": (["blue", "red"], ["blue", "yellow"], ["blue", "red"]),
        "over_existing": (["red", "red"], ["yellow", "yellow"], ["green", "red"]),
    }[policy]
    opening_picture = picture(mural)
    _expect(opening_picture["revision_id"], opened["target_revision_id"], "opening revision")
    if opened["target_revision_id"] == target["revision_id"]:
        raise AssertionError("opening must create a target revision")
    _expect(opening_picture["pixels"], [opening], "opening colors")
    opening_edition = publish(mural, opened["target_revision_id"])

    draw(mural, "T", "yellow-fill", "fill", 1, "yellow")
    _expect(picture(mural)["pixels"], [covered], "fill uses the visible colors")
    draw(mural, "S", "green-source", "point", 0, "green")
    _expect(picture(mural)["pixels"], [covered], "source change stays below the fill")
    undo(mural, "T", "undo-yellow", "yellow-fill")
    _expect(picture(mural)["pixels"], [after_yellow], "withdrawal reveals the chosen layer")
    undo(mural, "T", "undo-old-blue", "old-blue")
    _expect(picture(mural)["pixels"], [["green", "red"]], "latest source colors are exposed")

    draw(mural, "T", "same-green", "point", 0, "green")
    undo(mural, "S", "undo-source-green", "green-source")
    _expect(picture(mural)["pixels"], [["green", "red"]], "same-color point still covers")
    mural.reopen()
    heads = picture(mural, "S"), picture(mural)
    _expect(request(mural, "/color-window", WINDOW), opened, "original opening receipt")
    request(mural, "/color-window", dict(WINDOW, end_col=1), status=409)
    request(mural, "/color-window", dict(WINDOW, window_id="reverse",
                                        source_canvas_id="T", target_canvas_id="S"), status=409)
    _expect((picture(mural, "S"), picture(mural)), heads, "retries and conflicts preserve heads")
    undo(mural, "T", "undo-same-green", "same-green")
    _expect(picture(mural)["pixels"], [["red", "red"]], "reveal current source after withdrawal")

    previous = picture(mural)
    draw(mural, "S", "blue-source", "point", 0, "blue")
    refreshed = picture(mural)
    _expect(refreshed["pixels"], [["blue", "red"]], "source write is visible before target fill")
    if refreshed["revision_id"] == previous["revision_id"]:
        raise AssertionError("visible source change must create a target revision")
    draw(mural, "T", "right-fill", "fill", 1, "yellow")
    before_undo = picture(mural)
    _expect(before_undo["pixels"], [["blue", "yellow"]], "fill after source change")
    undo(mural, "S", "undo-source-blue", "blue-source")
    final = picture(mural)
    _expect(final["pixels"], [["red", "yellow"]], "source undo preserves the fill coverage")
    if final["revision_id"] == before_undo["revision_id"]:
        raise AssertionError("visible source withdrawal must create a target revision")
    frozen = picture(mural, revision_id=opened["target_revision_id"])
    _expect(frozen, opening_picture, "opening picture retains its original colors")
    _expect(fetch(mural, old_edition), old_edition, "pre-window publication")
    _expect(fetch(mural, opening_edition), opening_edition, "opening publication")
    return {"opening_receipt": opened, "opening_picture": frozen,
            "source_refresh": refreshed, "after_source_undo": final,
            "reissued_edition": fetch(mural, opening_edition)}


def main():
    parser = argparse.ArgumentParser(description="Run the two-wall HTTP scenario")
    parser.add_argument("mode", choices=("prepare", "check"))
    args = parser.parse_args()
    with TemporaryDirectory(prefix="songqiao-window-") as directory:
        with LocalMural(Path(directory) / "mural.sqlite3") as mural:
            if args.mode == "prepare":
                _, _, edition = prepare(mural)
                mural.reopen()
                reissued = fetch(mural, edition)
                _expect(reissued, edition, "original V1 publication after reopen")
                result = {"source": picture(mural, "S"), "target": picture(mural),
                          "reissued_edition": reissued}
            else:
                result = check_window(mural)
            print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
