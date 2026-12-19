from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class BandeauInstallerTests(SimpleTestCase):
    def test_la_consigne_pour_iphone_reste_cachee_ailleurs(self):
        # « .installer span { display: block } » l'emportait sur l'attribut hidden : un téléphone
        # Android lisait « Touchez le bouton Partager de Safari ».
        css = (Path(settings.BASE_DIR) / "static/css/site.css").read_text(encoding="utf-8")
        self.assertIn(".installer [hidden] {\n  display: none;", css)
