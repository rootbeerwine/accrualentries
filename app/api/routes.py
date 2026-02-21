import json
from datetime import datetime, timezone

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import TokenCipher, verify_intuit_webhook_signature
from app.db.session import get_db
from app.models import Company, AccrualJob
from app.workers.queue import accrual_queue

settings = get_settings()
router = APIRouter()
templates = Jinja2Templates(directory='app/templates')

oauth = OAuth()
oauth.register(
    name='intuit',
    client_id=settings.intuit_client_id,
    client_secret=settings.intuit_client_secret,
    authorize_url='https://appcenter.intuit.com/connect/oauth2',
    access_token_url='https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer',
    client_kwargs={'scope': 'com.intuit.quickbooks.accounting'},
)


@router.get('/health')
def health():
    return {'status': 'ok'}


@router.get('/auth/start')
async def auth_start(request: Request):
    return await oauth.intuit.authorize_redirect(request, settings.intuit_redirect_uri)


@router.get('/auth/callback')
async def auth_callback(request: Request, db: Session = Depends(get_db)):
    token = await oauth.intuit.authorize_access_token(request)
    realm_id = request.query_params.get('realmId')
    if not realm_id:
        raise HTTPException(status_code=400, detail='Missing realmId')

    cipher = TokenCipher(settings.token_encryption_key)
    company = db.execute(select(Company).where(Company.realm_id == realm_id)).scalar_one_or_none()
    if not company:
        company = Company(
            realm_id=realm_id,
            access_token_encrypted=cipher.encrypt(token['access_token']),
            refresh_token_encrypted=cipher.encrypt(token['refresh_token']),
            token_expires_at=datetime.now(timezone.utc),
            token_updated_at=datetime.utcnow(),
        )
        db.add(company)
    else:
        company.access_token_encrypted = cipher.encrypt(token['access_token'])
        company.refresh_token_encrypted = cipher.encrypt(token['refresh_token'])
        company.token_updated_at = datetime.utcnow()

    db.commit()
    return RedirectResponse(url='/dashboard')


@router.post('/webhooks')
async def webhooks(request: Request, db: Session = Depends(get_db)):
    body = await request.body()
    signature = request.headers.get('intuit-signature', '')
    if not verify_intuit_webhook_signature(body, signature, settings.intuit_webhook_verifier_token):
        raise HTTPException(status_code=401, detail='Invalid signature')

    payload = json.loads(body)
    for notification in payload.get('eventNotifications', []):
        realm_id = notification.get('realmId')
        company = db.execute(select(Company).where(Company.realm_id == realm_id)).scalar_one_or_none()
        if not company:
            continue
        for event in notification.get('dataChangeEvent', {}).get('entities', []):
            name = event.get('name')
            if name not in {'Bill', 'Purchase'}:
                continue
            accrual_queue.enqueue('app.workers.tasks.process_event_job', company.id, name, event.get('id'))
    return {'status': 'accepted'}


@router.get('/dashboard', response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    jobs = db.execute(select(AccrualJob).order_by(desc(AccrualJob.created_at)).limit(100)).scalars().all()
    return templates.TemplateResponse('dashboard.html', {'request': request, 'jobs': jobs})


@router.get('/settings', response_class=HTMLResponse)
def settings_page(request: Request, db: Session = Depends(get_db)):
    company = db.execute(select(Company).order_by(Company.id.asc())).scalar_one_or_none()
    return templates.TemplateResponse('settings.html', {'request': request, 'company': company})


@router.post('/settings')
async def update_settings(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    company = db.execute(select(Company).order_by(Company.id.asc())).scalar_one_or_none()
    if not company:
        raise HTTPException(status_code=404, detail='No connected company')
    company.prepaid_account_name = str(form.get('prepaid_account_name') or 'Prepaid Expenses')
    company.auto_create_prepaid = bool(form.get('auto_create_prepaid'))
    db.commit()
    return RedirectResponse('/settings', status_code=303)
