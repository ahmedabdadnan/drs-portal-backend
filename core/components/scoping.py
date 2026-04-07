def get_company_filter(request):
    if request.user.is_superuser:
        return {}
    membership = request.user.company_memberships.filter(state="active").first()
    if membership:
        return {"company": membership.company}
    return {"pk__in": []}


def remap_company_filter(company_filter, field_prefix):
    if not company_filter:
        return {}
    if "pk__in" in company_filter:
        return {"pk__in": []}
    return {field_prefix: company_filter["company"]}
