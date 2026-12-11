"""Front Desk -> Back-dated stays: a Finance / Hotel Admin user may enter a
stay that already started (a walk-in caught up late), and only when the
property allows it."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, get_datetime, nowdate

from kamra import api
from kamra.settings import save_settings
from kamra.tests.audit_fixtures import ensure_user


class TestBackdatedReservations(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")  # nosemgrep: frappe-setuser -- test fixture
		frappe.local.lang = "en"
		self.today = nowdate()
		self.yesterday = str(add_days(self.today, -1))
		self.prop = frappe.get_doc({"doctype": "Property",
			"property_name": "TEST BACKDATE " + frappe.generate_hash(length=8),
			"pets_allowed": 0}).insert(ignore_permissions=True).name
		self.rt = frappe.get_doc({"doctype": "Room Type", "property": self.prop,
			"room_type_code": "SGL", "room_type_name": "Single", "base_price": 700,
			"tax_percent": 0, "adults_capacity": 2}
		).insert(ignore_permissions=True).name
		self.room = frappe.get_doc({"doctype": "Room", "property": self.prop,
			"room_type": self.rt, "room_number": "502",
			"housekeeping_status": "Clean"}).insert(ignore_permissions=True).name

	def walk_in(self, **extra):
		return api.walk_in(self.prop, self.rt, self.room, self.today,
		                   "Ahmed Affan Ali", check_in_date=self.yesterday,
		                   adults=2, **extra)

	def test_a_past_stay_is_refused_by_default(self):
		with self.assertRaises(frappe.ValidationError):
			self.walk_in(defer_check_in=1)

	def test_the_setting_lets_an_admin_backdate_a_walk_in(self):
		save_settings(self.prop, "front-desk",
		              {"allow_backdated_reservations": 1})
		out = self.walk_in(check_in_time="09:55")
		res = frappe.get_doc("Reservation", out["reservation"])
		self.assertEqual(res.status, "Checked In")
		self.assertEqual(str(res.check_in_date), self.yesterday)
		self.assertEqual(str(get_datetime(res.actual_check_in)),
		                 f"{self.yesterday} 09:55:00")

	def test_a_user_without_a_backdating_role_is_still_refused(self):
		save_settings(self.prop, "front-desk",
		              {"allow_backdated_reservations": 1})
		desk = ensure_user("ut-backdate-desk@example.com", ["Front Desk"])
		frappe.set_user(desk)  # nosemgrep: frappe-setuser -- test fixture
		with self.assertRaises(frappe.ValidationError):
			self.walk_in(defer_check_in=1)
