from django.utils.safestring import mark_safe
from django import template
from django.utils.translation import gettext
from web_project.template_helpers.theme import TemplateHelper
from django.contrib.auth.decorators import user_passes_test

register = template.Library()


# Register tags as an adapter for the Theme class usage in the HTML template


@register.simple_tag
def get_theme_variables(scope):
    return mark_safe(TemplateHelper.get_theme_variables(scope))


@register.simple_tag
def get_theme_config(scope):
    return mark_safe(TemplateHelper.get_theme_config(scope))


@register.filter
def filter_by_url(submenu, url):
    if submenu:
        for subitem in submenu:
            subitem_url = subitem.get("url")
            if subitem_url == url.path or subitem_url == url.resolver_match.url_name:
                return True

            # Recursively check for submenus
            elif subitem.get("submenu"):
                if filter_by_url(subitem["submenu"], url):
                    return True

    return False


# Check if the user has the group
@register.filter
def has_group(user, group):
    if user.groups.filter(name=group).exists():
        return True

# Check if the user has the permission
@register.filter
def has_permission(user, permission):
    if user.has_perm(permission):
        return True


# For checking if the user group is admin
@register.filter(name="is_admin")
def is_admin(user):
    return user.groups.filter(name="admin").exists()

@register.filter(name="admin_required")
def admin_required(view_func):
    return user_passes_test(is_admin, login_url='login')(view_func)


# For checking if the user group is client
@register.filter(name="is_client")
def is_client(user):
    return user.groups.filter(name="client").exists()

@register.filter(name="client_required")
def client_required(view_func):
    return user_passes_test(is_client, login_url='login')(view_func)


# For checking if is_superuser
@register.filter(name="is_superuser")
def is_superuser(user):
    return user.is_superuser

@register.filter(name="superuser_required")
def superuser_required(view_func):
    return user_passes_test(is_superuser, login_url='login')(view_func)


# For checking if is_staff
@register.filter(name="is_staff")
def is_staff(user):
    return user.is_staff

@register.filter(name="staff_required")
def staff_required(view_func):
    return user_passes_test(is_staff, login_url='login')(view_func)

@register.simple_tag
def current_url(request):
    return request.build_absolute_uri()


@register.filter(name="trans_value")
def trans_value(value):
    if value is None:
        return ""
    return gettext(str(value))


@register.filter(name="translate_admin_header")
def translate_admin_header(value, class_attrib=""):
    if value is None:
        return ""
    raw = str(value)
    normalized = raw.strip().replace("_", " ").lower()
    class_text = str(class_attrib or "")
    class_map = {
        "column-document_version": "Document Version",
        "column-company": "Company",
        "column-project": "Project",
        "column-state": "State",
        "column-progress_percent": "Progress Percent",
        "column-retry_count": "Retry Count",
        "column-source_type": "Source Type",
        "column-is_dead_letter": "Is Dead Letter",
        "column-ocr_engine": "OCR Engine",
        "column-chunk_strategy": "Chunk Strategy",
        "column-embedding_model": "Embedding Model",
        "column-max_retries": "Max Retries",
        "column-auto_ingest_on_upload": "Auto Ingest On Upload",
        "column-name": "Name",
        "column-slug": "Slug",
        "column-display_available": "Available",
        "column-display_health": "Health",
        "column-base_url": "Base URL",
        "column-context_window": "Context Window",
        "column-provider_type": "Provider Type",
        "column-provider": "Provider",
        "column-model_type": "Model Type",
        "column-model_id": "Model ID",
        "column-display_name": "Display Name",
        "column-classifier_model": "Classifier Model",
        "column-default_embedding_model": "Default Embedding Model",
        "column-display_budget_status": "Budget",
    }
    for css_key, canonical in class_map.items():
        if css_key in class_text:
            return gettext(canonical)
    canonical_map = {
        "retry count": "Retry Count",
        "progress percent": "Progress Percent",
        "document version": "Document Version",
        "company": "Company",
        "project": "Project",
        "state": "State",
        "source type": "Source Type",
        "is dead letter": "Is Dead Letter",
        "ocr engine": "OCR Engine",
        "chunk strategy": "Chunk Strategy",
        "embedding model": "Embedding Model",
        "max retries": "Max Retries",
        "auto ingest on upload": "Auto Ingest On Upload",
        "name": "Name",
        "slug": "Slug",
        "available": "Available",
        "health": "Health",
        "base url": "Base URL",
        "context window": "Context Window",
        "provider type": "Provider Type",
        "provider": "Provider",
        "model type": "Model Type",
        "model id": "Model ID",
        "display name": "Display Name",
        "classifier model": "Classifier Model",
        "default embedding model": "Default Embedding Model",
        "budget": "Budget",
    }
    return gettext(canonical_map.get(normalized, raw))


@register.filter(name="model_count_label")
def model_count_label(cl):
    model_name = getattr(getattr(cl, "opts", None), "model_name", "")
    is_single = int(getattr(cl, "result_count", 0)) == 1
    labels = {
        "category": ("Category", "Categories"),
        "tag": ("Tag", "Tags"),
        "document": ("Document", "Documents"),
        "documentversion": ("Document Version", "Document Versions"),
        "documentchunk": ("Document Chunk", "Document Chunks"),
        "company": ("Company", "Companies"),
        "companymembership": ("Company Membership", "Company Memberships"),
        "certificationtype": ("Certification Type", "Certification Types"),
        "companycertification": ("Company Certification", "Company Certifications"),
        "project": ("Project", "Projects"),
        "projectmembership": ("Project Membership", "Project Memberships"),
        "projectcompanyaccess": ("Project Company Access", "Project Company Accesses"),
        "user": ("User", "Users"),
        "role": ("Role", "Roles"),
        "permission": ("Permission", "Permissions"),
        "roleassignment": ("Role Assignment", "Role Assignments"),
        "directpermissiongrant": ("Direct Permission Grant", "Direct Permission Grants"),
        "datasource": ("Data Source", "Data Sources"),
        "sourcesyncjob": ("Source Sync Job", "Source Sync Jobs"),
        "sourceitem": ("Source Item", "Source Items"),
        "ingestionjob": ("Ingestion Job", "Ingestion Jobs"),
        "secretvaultentry": ("Vault Entry", "Vault Entries"),
        "modelprovider": ("Model Provider", "Model Providers"),
        "modelregistration": ("Model Registration", "Model Registrations"),
        "orchestratorconfig": ("Orchestrator Config", "Orchestrator Configs"),
        "agentdefinition": ("Agent", "Agents"),
        "orchestratorrequestlog": ("Orchestrator Request Log", "Orchestrator Request Logs"),
        "department": ("Department", "Departments"),
    }
    if model_name in labels:
        singular, plural = labels[model_name]
    else:
        singular = str(getattr(cl.opts, "verbose_name", ""))
        plural = str(getattr(cl.opts, "verbose_name_plural", ""))
    return gettext(singular if is_single else plural)
