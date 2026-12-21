from django.conf import settings
from django.test import Client, SimpleTestCase


class DashboardTests(SimpleTestCase):
    def test_market_data_agent_rejects_bad_input(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get('/')
        response = client.post('/api/market-data/', {'stock':'', 'years':5}, content_type='application/json',
                               HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 400)
    def test_layout_switch(self):
        for url in ("/", "/?view=unknown"):
            page = self.client.get(url)
            self.assertTemplateUsed(page, "index.html")
            self.assertContains(page, 'href="/?view=classic"')
        classic = self.client.get("/?view=classic")
        self.assertTemplateUsed(classic, "classic.html")
        self.assertContains(classic, 'href="/"')
        self.assertContains(classic, "RELIANCE.NS")
        self.assertIn("csrftoken", classic.cookies)

    def test_stocks_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get("/")
        self.assertNotContains(page, "Synthetic demo")
        self.assertNotContains(page, "{{ csrf_token }}")
        url = "/api/research/"
        self.assertEqual(client.post(url, {}, content_type="application/json").status_code, 403)
        for ticker in ("RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK"):
            symbol = ticker + ".NS"
            self.assertContains(page, symbol)
            response = client.post(url, {"symbol":symbol, "bps":5}, content_type="application/json",
                                   HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
            result = response.json()
            self.assertIn("band", result["study"])
            self.assertEqual(result["day"], "2026-12-15")

    def test_csv(self):
        contents = (settings.BASE_DIR / "data" / "TCS.NS.csv").read_text()
        response = self.client.post("/api/research/",{"csv":contents,"bps":6},content_type="application/json")
        self.assertEqual(response.json()["status"],"Uploaded CSV")
        self.assertEqual(self.client.post("/api/research/",{"csv":"bad","bps":6},content_type="application/json").status_code,400)
