# Batch 2 demo data and cleanup

## Load sample data

From the project directory, run

```sh
.venv/bin/python manage.py migrate
.venv/bin/python manage.py load_demo_data --set-password
```

The second command prompts for a password when it creates the demo customer.
Without `--set-password`, the new customer has no usable login password.
Existing accounts and their passwords are left unchanged. The demo username is
`soul_demo_customer`.

The command creates bilingual categories, eight sample products with original
illustrations, and missing store, mascot and footer settings. Repeating it
preserves existing product edits and uploaded images. It also adds the
Shopping guide footer link if that link is missing. Demo orders and payments
are not created.

## Run the affected tests

```sh
.venv/bin/python manage.py test \
  catalog.tests.BatchTwoDisplayTests \
  catalog.tests.StorefrontTests.test_mascot_family_appears_on_homepage_and_rue_in_empty_cart \
  catalog.tests.StorefrontTests.test_shared_navigation_and_footer_credit_are_bilingual \
  catalog.tests.StorefrontTests.test_home_and_catalog_load \
  catalog.tests.OrderManagementTests.test_order_csv_contains_selected_order \
  catalog.tests.OrderManagementTests.test_dashboard_reports_simulated_sales_separately \
  catalog.tests.OrderManagementTests.test_admin_can_review_shipping_and_change_order_status_safely
```

## Cleanup candidates

- `static/images/mascots/rue-bear.svg`, `mimi-cat.svg` and
  `noa-rabbit.svg` have no current source references. They may be archived
  after confirming they are no longer needed for artwork.
- `staticfiles/` contains generated copies from `collectstatic`. Treat it
  as deployment output and regenerate it when needed.
- `templates/admin/dashboard.html` is in use. Keep it.
- Only the project `manage.py` was found. No unused `admin.html` or backup
  management scripts were found in the source scan.
- The older `MascotSettings` model still supplies a fallback widget. Keep it
  while existing settings may depend on it.
