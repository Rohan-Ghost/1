from services.amplify_service import deploy_frontend


def deploy(project):
    result = deploy_frontend(project)
    if isinstance(result, dict):
        url = result.get("liveUrl") or result.get("websiteUrl") or result.get("url") or ""
        return {"status": "live", "url": url, **result}
    return {"status": "live", "url": result}
