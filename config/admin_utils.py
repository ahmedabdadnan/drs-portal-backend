from unfold.admin import ModelAdmin

STATE_LABELS = {
    "active": "success",
    "suspended": "warning",
    "revoked": "danger",
    "archived": "info",
    "failed": "danger",
    "cancelled": "warning",
    "verified": "success",
}


class BaseProjectAdmin(ModelAdmin):
    compressed_fields = True
    warn_unsaved_form = True
    list_filter_submit = True
    list_filter_sheet = True
    list_fullwidth = True
    list_per_page = 50
    change_form_show_cancel_button = True
