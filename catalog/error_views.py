from django.http import HttpResponse


def _error_response(request, status_code, title_en, title_zh, detail_en, detail_zh):
    english = getattr(request, 'LANGUAGE_CODE', 'zh-hant') == 'en'
    title = title_en if english else title_zh
    detail = detail_en if english else detail_zh
    home = 'Back to the store' if english else '返回商店首頁'
    html = f'''<!doctype html>
<html lang="{'en' if english else 'zh-Hant'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{status_code} · {title} | Soul in Archive</title>
<style>body{{margin:0;background:#fbf8f4;color:#443c39;font:16px/1.7 system-ui,sans-serif}}main{{box-sizing:border-box;width:min(100% - 36px,660px);margin:12vh auto;padding:clamp(26px,6vw,56px);background:#fff;border:1px solid #eee3dd;text-align:center}}p{{color:#766964}}a{{display:inline-block;margin-top:14px;padding:12px 20px;background:#443c39;color:white;text-decoration:none}}small{{color:#a98982;letter-spacing:.12em}}</style></head>
<body><main><small>SOUL IN ARCHIVE · {status_code}</small><h1>{title}</h1><p>{detail}</p><a href="/">{home}</a></main></body></html>'''
    return HttpResponse(html, status=status_code, content_type='text/html; charset=utf-8')


def page_not_found(request, exception):
    return _error_response(request, 404, 'Page not found', '找不到頁面', 'This page may have moved or no longer exists.', '這個頁面可能已移動或不存在。')


def bad_request(request, exception):
    return _error_response(request, 400, 'Request could not be read', '無法讀取此請求', 'Please return to the store and try again.', '請返回商店並再試一次。')


def permission_denied(request, exception):
    return _error_response(request, 403, 'You cannot open this page', '目前無法開啟此頁面', 'Your account does not have access to this page.', '你的帳戶沒有此頁面的存取權限。')


def server_error(request):
    # Keep this handler independent of the database so it can still render during an outage.
    return _error_response(request, 500, 'Something went wrong', '發生一些問題', 'Please try again in a little while.', '請稍後再試。')
