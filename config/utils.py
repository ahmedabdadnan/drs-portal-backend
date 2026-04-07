import os


def get_environment_name(request):
    return os.environ.get("ENVIRONMENT_NAME", "Development")
