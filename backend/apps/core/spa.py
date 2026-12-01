from django.conf import settings
from django.http import FileResponse, Http404


def spa_index(request):
    path = settings.SPA_INDEX
    if not path.exists():
        raise Http404('The web app is not built into this server.')
    response = FileResponse(open(path, 'rb'), content_type='text/html; charset=utf-8')
    response['Cache-Control'] = 'no-cache'
    return response
