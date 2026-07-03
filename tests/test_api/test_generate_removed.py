"""One-shot generate endpoints are removed; users must use the step-by-step flow."""


async def test_generate_oneshot_endpoint_removed(auth_client, sample_project):
    pid = sample_project["id"]
    res = await auth_client.post(f"/api/v1/projects/{pid}/generate")
    assert res.status_code == 404


async def test_generate_stream_endpoint_removed(auth_client, sample_project):
    pid = sample_project["id"]
    res = await auth_client.post(f"/api/v1/projects/{pid}/generate/stream")
    assert res.status_code == 404
