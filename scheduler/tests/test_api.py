from django.test import SimpleTestCase


class ApiSmokeTests(SimpleTestCase):
    def test_openapi_schema_route_is_available(self):
        response = self.client.get("/api/schema/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"].split(";")[0], "application/vnd.oai.openapi")
