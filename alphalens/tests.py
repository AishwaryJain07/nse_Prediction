import csv
import io
import json
import tempfile
from pathlib import Path
from django.test import Client, SimpleTestCase
from .views import demo_rows


class DashboardTests(SimpleTestCase):
    def test_demo_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        with tempfile.TemporaryDirectory() as folder, self.settings(BASE_DIR=Path(folder)):
            response = client.get("/")
            self.assertContains(response, "Synthetic demo")
            self.assertNotContains(response, "{{ csrf_token }}")
        payload = {"symbol":"DEMO", "bps":5}
        self.assertEqual(client.post("/api/research/",payload,content_type="application/json").status_code,403)
        response = client.post("/api/research/",payload,content_type="application/json",
                               HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
        self.assertIn("band",response.json()["study"])

    def test_csv(self):
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(["Date","Open","Close"])
        writer.writerows(demo_rows())
        response = self.client.post("/api/research/",{"csv":stream.getvalue(),"bps":6},content_type="application/json")
        self.assertEqual(response.json()["status"],"Uploaded CSV")
        self.assertEqual(self.client.post("/api/research/",{"csv":"bad","bps":6},content_type="application/json").status_code,400)
