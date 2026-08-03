def validate_project(project_data):

    issues = []

    if "auth" not in project_data:
        issues.append("Missing authentication")

    return {
        "valid": len(issues) == 0,
        "issues": issues
    }