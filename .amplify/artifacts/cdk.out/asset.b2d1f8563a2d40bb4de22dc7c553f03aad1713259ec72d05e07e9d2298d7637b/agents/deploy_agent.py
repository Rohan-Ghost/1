from services.amplify_service import deploy_frontend

def deploy(project):

    url = deploy_frontend(project)

    return {
        "status": "live",
        "url": url
    }