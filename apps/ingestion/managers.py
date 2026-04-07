from django.db import models


class IngestionJobQuerySet(models.QuerySet):
    def for_company(self, company_id):
        return self.filter(company_id=company_id)


class IngestionJobManager(models.Manager):
    def get_queryset(self):
        return IngestionJobQuerySet(self.model, using=self._db)

    def for_company(self, company_id):
        return self.get_queryset().for_company(company_id)
