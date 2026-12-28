# Soul in Archive — Project review

## Scope and verification

Reviewed Django settings, routes, models, views, forms, admin registrations, templates, static assets and automated tests. The full suite ran with `.venv/bin/python -B manage.py test` against Django's test database. The latest run reported **66 tests, OK**. The homepage, catalog and one product detail page were inspected in a browser using a separate database copy. Physical devices and the final collection-link change were not visually retested.

## Feature inventory

| Area | Implemented behavior | Verification and limits |
| --- | --- | --- |
| Storefront | Homepage, featured and new products, category navigation, bilingual copy, search suggestions, price filtering and sorting | Covered by storefront tests. Homepage product sections exclude out-of-stock products. |
| Product details | Images, descriptions, material, photo source, fit notes, size guide, size/color selection, stock display and reviews | Automated tests cover selection, sold-out products and review eligibility. Stock is shared per product. |
| Cart and checkout | Session cart, quantity changes, removal, guest or account checkout, Taiwan address selectors, shipping fees and voucher redemption | Automated tests cover checkout, stock validation and shipping. Home delivery costs NT$100, convenience-store delivery NT$60, with free shipping from NT$2,000 in product subtotal. |
| Accounts | Registration, login, logout, password reset, profile picture, saved addresses, order history and voucher display | Account and ownership tests pass. Account history currently shows up to 20 orders. |
| Orders and payments | Database orders and item snapshots, order lookup, tracking, simulated card/ATM/store payment, retry and admin simulated refund | Payment tests pass. Simulation requires `DEBUG=True`; no real gateway is connected. Unpaid pending orders expire after 30 minutes on a relevant request. |
| Administration | Django authentication, product/category and image management, order status and shipping, CSV export, vouchers, review moderation, store and footer settings | Admin and synchronization tests pass. Simulated totals are separate from verified sales. |
| Brand and presentation | Shared logo, responsive CSS, optional Christmas theme and background, banner/video, configurable mascot characters and group introduction | Template and settings tests cover selected behavior. No browser or device visual audit was performed. |
| Information | Help, privacy, about, contact, Taiwan/TWD selection, shopping guide, sitemap and robots routes | Information-page tests pass. Region selection currently offers Taiwan/TWD only. |

## Corrections in this review

Zero sale prices now display and calculate consistently. Payment controls are hidden when simulation is disabled. The profile voucher list excludes vouchers whose start date is in the future. Homepage new-arrival and sale tiles now use the corresponding product filters. Regression tests cover these cases.

## Remaining limitations and verification needs

The simulation retains a legacy success submission path without payment-detail fields. This is demonstration behavior and must not be treated as payment verification. Real payment integration and production media delivery are absent. SQLite does not provide row locks for `select_for_update()`. Expiration is request-driven, and assumes pending orders already reserved stock. Test browser layouts, keyboard interaction and actual uploaded media separately. Additional tests are warranted for simultaneous checkout/expiry, admin reopening expired orders and production-mode display.

No Word report was found in the repository. The existing report must be supplied before its contents can be updated.

## 第七章測試結果摘要

本次於本機執行 `.venv/bin/python -B manage.py test`，共執行 66 項測試，耗時 4.571 秒，結果為 `OK`。Django 系統檢查未發現問題。測試使用獨立測試資料庫。

付款流程僅供模擬，須在 `DEBUG=True` 時使用，不會收取真實款項。測試涵蓋付款狀態、重複提交及逾時庫存釋放。SQLite 不支援資料列鎖定，因此並行訂單的鎖定效果仍需使用支援該功能的資料庫另行驗證。
