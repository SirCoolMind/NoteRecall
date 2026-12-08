"""Tags on meetings: cleaned on save, listed by use, kept through processing."""

from noterecall import server
from conftest import wait_for
from test_corrections import seed


def test_clean_tags():
    assert server.clean_tags(["  Kewangan ", "kewangan", "Ops   team", "", "x" * 40]) == ["Kewangan", "Ops team", "x" * 30]
    assert server.clean_tags("not a list") == []
    assert len(server.clean_tags([f"t{i}" for i in range(50)])) == server.MAX_TAGS


def test_patch_and_list_tags(client, data_dir):
    seed(data_dir, mid="a")
    seed(data_dir, mid="b")
    assert client.patch("/api/meetings/a", json={"tags": ["Kewangan", "Q4"]}).json()["tags"] == ["Kewangan", "Q4"]
    client.patch("/api/meetings/b", json={"tags": ["kewangan"]})
    assert client.get("/api/tags").json() == [{"tag": "Kewangan", "count": 2}, {"tag": "Q4", "count": 1}]
    listed = {m["id"]: m.get("tags") for m in client.get("/api/meetings").json()}
    assert listed == {"a": ["Kewangan", "Q4"], "b": ["kewangan"]}
    assert client.patch("/api/meetings/a", json={"tags": []}).json()["tags"] == []


def test_tags_added_while_processing_survive(client, fake_pipeline, upload):
    fake_pipeline.pause()
    mid = upload()
    assert fake_pipeline.reached_pause.wait(10)
    client.patch(f"/api/meetings/{mid}", json={"tags": ["Ops"]})
    fake_pipeline.resume()
    wait_for(lambda: client.get(f"/api/meetings/{mid}").json()["meta"]["status"] == "done")
    assert client.get(f"/api/meetings/{mid}").json()["meta"]["tags"] == ["Ops"]
