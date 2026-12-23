from app.modules.identity import models as identity_models
from app.modules.organizations import models as organization_models
from app.modules.crm import models as crm_models

__all__ = [
    "identity_models",
    "organization_models",
    "crm_models",
    "project_models",
]

from app.modules.services.models import Service  # noqa: F401, E402

from app.modules.sales import models as sales_models  # noqa: F401, E402


from app.modules.projects import models as project_models  # noqa: F401, E402

from app.modules.about_cms import models as about_models  # noqa: F401
