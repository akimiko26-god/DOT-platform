"""Отчёты для владельцев компаний и администратора платформы."""

from collections import Counter, defaultdict
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.auth import get_admin_user, get_company_for_user, get_current_user
from app.database import get_db
from app.models import (
    CatalogItem,
    Company,
    CompanyMember,
    Customer,
    Lead,
    LeadComment,
    LeadStatus,
    PageView,
    User,
)
from app.permissions import is_owner, user_company_ids
from app.presence import is_user_online
from app.report_utils import (
    apply_lead_filters,
    build_xlsx,
    default_date_from,
    fmt_dt,
    lead_kpis,
    parse_date,
    source_label,
    status_label,
)

company_router = APIRouter(prefix="/api/companies/{company_id}/reports", tags=["reports"])
admin_router = APIRouter(prefix="/api/admin/reports", tags=["admin-reports"])


def _filter_params(
    date_from: str | None = None,
    date_to: str | None = None,
    status: str | None = None,
    source: str | None = None,
):
    df = parse_date(date_from, default_date_from())
    dt = parse_date(date_to, datetime.utcnow())
    return df, dt, status or None, source or None


def _company_leads(db: Session, company_id: int, df, dt, status, source) -> list[Lead]:
    q = db.query(Lead).options(joinedload(Lead.comments)).filter(Lead.company_id == company_id)
    q = apply_lead_filters(q, date_from=df, date_to=dt, status=status, source=source)
    return q.order_by(Lead.created_at.desc()).all()


# ——— Company owner reports ———


@company_router.get("/summary")
def company_report_summary(
    company_id: int,
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    status: str | None = Query(None),
    source: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_company_for_user(company_id, user, db, module="leads")
    df, dt, st, src = _filter_params(date_from, date_to, status, source)
    leads = _company_leads(db, company_id, df, dt, st, src)
    kpis = lead_kpis(leads)

    customers_q = db.query(Customer).filter(Customer.company_id == company_id)
    if df:
        customers_q = customers_q.filter(Customer.created_at >= df)
    if dt:
        customers_q = customers_q.filter(Customer.created_at <= dt.replace(hour=23, minute=59, second=59))
    customers = customers_q.all()

    views = (
        db.query(func.count(PageView.id))
        .filter(PageView.company_id == company_id)
        .scalar()
        or 0
    )
    catalog_count = (
        db.query(func.count(CatalogItem.id)).filter(CatalogItem.company_id == company_id).scalar() or 0
    )
    published = (
        db.query(func.count(CatalogItem.id))
        .filter(CatalogItem.company_id == company_id, CatalogItem.is_published == True)
        .scalar()
        or 0
    )

    status_rows = [
        {"status": status_label(k), "count": v}
        for k, v in Counter(l.status for l in leads).items()
    ]
    source_rows = [
        {"source": source_label(k), "count": v}
        for k, v in Counter(l.source for l in leads).items()
    ]

    return {
        "period_from": df.strftime("%Y-%m-%d") if df else None,
        "period_to": dt.strftime("%Y-%m-%d") if dt else None,
        "kpis": {
            **kpis,
            "customers_total": len(customers),
            "customers_vip": sum(1 for c in customers if c.is_vip),
            "customers_repeat": sum(1 for c in customers if c.visit_count > 1),
            "page_views": views,
            "conversion_rate": round(len(leads) / views * 100, 2) if views else 0.0,
            "catalog_items": catalog_count,
            "catalog_published": published,
        },
        "by_status": status_rows,
        "by_source": source_rows,
    }


@company_router.get("/leads")
def company_report_leads(
    company_id: int,
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    status: str | None = Query(None),
    source: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_company_for_user(company_id, user, db, module="leads")
    df, dt, st, src = _filter_params(date_from, date_to, status, source)
    leads = _company_leads(db, company_id, df, dt, st, src)
    return {
        "columns": ["ID", "Клиент", "Телефон", "Email", "Статус", "Причина отмены", "Источник", "Комментариев", "Создана", "Обновлена", "Сообщение"],
        "rows": [
            {
                "id": l.id,
                "client_name": l.client_name,
                "client_phone": l.client_phone or "—",
                "client_email": l.client_email or "—",
                "status": l.status.value,
                "status_label": status_label(l.status),
                "cancel_reason": l.cancel_reason or "—",
                "source": l.source.value,
                "source_label": source_label(l.source),
                "comments_count": len(l.comments or []),
                "created_at": l.created_at.isoformat(),
                "updated_at": l.updated_at.isoformat() if l.updated_at else None,
                "message": l.message or "",
            }
            for l in leads
        ],
    }


@company_router.get("/customers")
def company_report_customers(
    company_id: int,
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_company_for_user(company_id, user, db, module="leads")
    df, dt, _, _ = _filter_params(date_from, date_to, None, None)
    q = db.query(Customer).filter(Customer.company_id == company_id)
    if df:
        q = q.filter(Customer.created_at >= df)
    if dt:
        q = q.filter(Customer.created_at <= dt.replace(hour=23, minute=59, second=59))
    customers = q.order_by(Customer.created_at.desc()).all()
    lead_counts = dict(
        db.query(Lead.customer_id, func.count(Lead.id))
        .filter(Lead.company_id == company_id, Lead.customer_id.isnot(None))
        .group_by(Lead.customer_id)
        .all()
    )
    return {
        "columns": ["ID", "Имя", "Телефон", "Email", "VIP", "Визитов", "Заявок", "Создан"],
        "rows": [
            {
                "id": c.id,
                "name": c.name,
                "phone": c.phone or "—",
                "email": c.email or "—",
                "is_vip": c.is_vip,
                "visit_count": c.visit_count,
                "leads_count": lead_counts.get(c.id, 0),
                "created_at": c.created_at.isoformat(),
            }
            for c in customers
        ],
    }


@company_router.get("/team")
def company_report_team(
    company_id: int,
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_company_for_user(company_id, user, db, module="leads")
    df, dt, _, _ = _filter_params(date_from, date_to, None, None)
    lead_ids = [l.id for l in _company_leads(db, company_id, df, dt, None, None)]
    comments = (
        db.query(LeadComment)
        .filter(LeadComment.lead_id.in_(lead_ids or [-1]))
        .order_by(LeadComment.created_at.desc())
        .all()
    )
    by_author: dict[str, dict] = defaultdict(lambda: {"comments": 0, "job_title": ""})
    for c in comments:
        key = c.author_name or "—"
        by_author[key]["comments"] += 1
        if c.author_job_title:
            by_author[key]["job_title"] = c.author_job_title

    members = db.query(CompanyMember).filter(CompanyMember.company_id == company_id).all()
    member_rows = []
    for m in members:
        u = db.query(User).filter(User.id == m.user_id).first()
        if not u:
            continue
        member_rows.append(
            {
                "user_id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "job_title": m.job_title or u.job_title or "—",
                "role": m.role,
                "is_active": m.is_active,
                "perm_leads": m.perm_leads,
                "perm_crm": m.perm_crm,
                "comments_count": by_author.get(u.full_name, {}).get("comments", 0),
            }
        )

    return {
        "columns": ["Сотрудник", "Email", "Должность", "Комментариев", "Активен"],
        "activity": [
            {
                "author": name,
                "job_title": data["job_title"] or "—",
                "comments_count": data["comments"],
            }
            for name, data in sorted(by_author.items(), key=lambda x: -x[1]["comments"])
        ],
        "members": member_rows,
    }


@company_router.get("/export.xlsx")
def company_export_xlsx(
    company_id: int,
    report: str = Query("summary"),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    status: str | None = Query(None),
    source: str | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = get_company_for_user(company_id, user, db, module="leads")
    df, dt, st, src = _filter_params(date_from, date_to, status, source)
    period = f"{df.strftime('%d.%m.%Y') if df else '—'} — {dt.strftime('%d.%m.%Y') if dt else '—'}"
    meta = [f"Компания: {company.name}", f"Период: {period}"]

    if report == "leads":
        data = company_report_leads(company_id, date_from, date_to, status, source, user, db)
        headers = data["columns"]
        rows = [
            [
                r["id"], r["client_name"], r["client_phone"], r["client_email"],
                r["status_label"], r["cancel_reason"], r["source_label"], r["comments_count"],
                fmt_dt(datetime.fromisoformat(r["created_at"])),
                fmt_dt(datetime.fromisoformat(r["updated_at"]) if r["updated_at"] else None),
                r["message"],
            ]
            for r in data["rows"]
        ]
        title = f"Заявки — {company.name}"
        filename = f"leads_{company.slug}.xlsx"
    elif report == "customers":
        data = company_report_customers(company_id, date_from, date_to, user, db)
        headers = data["columns"]
        rows = [
            [
                r["id"], r["name"], r["phone"], r["email"],
                "Да" if r["is_vip"] else "Нет", r["visit_count"], r["leads_count"],
                fmt_dt(datetime.fromisoformat(r["created_at"])),
            ]
            for r in data["rows"]
        ]
        title = f"Клиенты — {company.name}"
        filename = f"customers_{company.slug}.xlsx"
    elif report == "team":
        data = company_report_team(company_id, date_from, date_to, user, db)
        headers = ["Сотрудник", "Email", "Должность", "Комментариев", "Активен"]
        rows = [
            [
                m["full_name"], m["email"], m["job_title"],
                m["comments_count"], "Да" if m["is_active"] else "Нет",
            ]
            for m in data["members"]
        ]
        meta.append("Активность менеджеров по комментариям к заявкам")
        title = f"Команда — {company.name}"
        filename = f"team_{company.slug}.xlsx"
    else:
        summary = company_report_summary(company_id, date_from, date_to, status, source, user, db)
        headers = ["Показатель", "Значение"]
        k = summary["kpis"]
        rows = [
            ["Всего заявок", k["total"]],
            ["Новые", k["new"]],
            ["В работе", k["in_progress"]],
            ["Ожидают ответа", k["waiting"]],
            ["Выполнены", k["done"]],
            ["Отменены", k["cancelled"]],
            ["Отработано (в работе + ожидание + выполнено)", k["processed"]],
            ["С комментариями", k["with_comments"]],
            ["Доля выполненных, %", k["completion_rate"]],
            ["Клиентов", k["customers_total"]],
            ["VIP-клиентов", k["customers_vip"]],
            ["Повторных клиентов", k["customers_repeat"]],
            ["Просмотров страниц", k["page_views"]],
            ["Конверсия, %", k["conversion_rate"]],
            ["Позиций каталога", k["catalog_items"]],
            ["На витрине", k["catalog_published"]],
        ]
        for item in summary["by_status"]:
            rows.append([f"Статус: {item['status']}", item["count"]])
        for item in summary["by_source"]:
            rows.append([f"Источник: {item['source']}", item["count"]])
        title = f"Сводный отчёт — {company.name}"
        filename = f"summary_{company.slug}.xlsx"

    buf = build_xlsx(title, headers, rows, sheet_name=report, meta_lines=meta)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ——— Admin platform reports ———


def _admin_leads(db: Session, df, dt, status, source, company_id: int | None = None) -> list[Lead]:
    q = db.query(Lead).options(joinedload(Lead.comments))
    if company_id:
        q = q.filter(Lead.company_id == company_id)
    q = apply_lead_filters(q, date_from=df, date_to=dt, status=status, source=source)
    return q.order_by(Lead.created_at.desc()).limit(2000).all()


@admin_router.get("/summary")
def admin_report_summary(
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    df, dt, _, _ = _filter_params(date_from, date_to, None, None)
    leads = _admin_leads(db, df, dt, None, None)
    kpis = lead_kpis(leads)
    return {
        "period_from": df.strftime("%Y-%m-%d") if df else None,
        "period_to": dt.strftime("%Y-%m-%d") if dt else None,
        "kpis": {
            "users_total": db.query(func.count(User.id)).scalar() or 0,
            "users_active": db.query(func.count(User.id)).filter(User.is_active == True).scalar() or 0,
            "companies_total": db.query(func.count(Company.id)).scalar() or 0,
            "companies_active": db.query(func.count(Company.id)).filter(Company.is_active == True).scalar() or 0,
            "employees_total": db.query(func.count(CompanyMember.id)).scalar() or 0,
            "customers_total": db.query(func.count(Customer.id)).scalar() or 0,
            **kpis,
        },
        "by_status": [{"status": status_label(k), "count": v} for k, v in Counter(l.status for l in leads).items()],
    }


@admin_router.get("/owners")
def admin_report_owners(
    is_active: str | None = Query(None),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    owner_ids = [r[0] for r in db.query(Company.owner_id).distinct().all()]
    q = db.query(User).filter(User.id.in_(owner_ids or [-1]))
    if is_active in ("true", "1"):
        q = q.filter(User.is_active == True)
    elif is_active in ("false", "0"):
        q = q.filter(User.is_active == False)
    owners = q.order_by(User.full_name).all()
    rows = []
    for u in owners:
        companies = db.query(Company).filter(Company.owner_id == u.id).all()
        active = sum(1 for c in companies if c.is_active)
        lead_count = db.query(func.count(Lead.id)).filter(Lead.company_id.in_([c.id for c in companies] or [-1])).scalar() or 0
        rows.append(
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "is_active": u.is_active,
                "is_online": is_user_online(u),
                "companies_count": len(companies),
                "companies_active": active,
                "leads_total": lead_count,
                "created_at": u.created_at.isoformat(),
                "company_names": ", ".join(c.name for c in companies),
            }
        )
    return {
        "columns": ["ID", "Владелец", "Email", "Компаний", "Активных", "Заявок", "Онлайн", "Регистрация"],
        "rows": rows,
    }


@admin_router.get("/companies")
def admin_report_companies(
    is_active: str | None = Query(None),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    q = db.query(Company)
    if is_active in ("true", "1"):
        q = q.filter(Company.is_active == True)
    elif is_active in ("false", "0"):
        q = q.filter(Company.is_active == False)
    companies = q.order_by(Company.name).limit(500).all()
    rows = []
    for c in companies:
        owner = db.query(User).filter(User.id == c.owner_id).first()
        leads = db.query(func.count(Lead.id)).filter(Lead.company_id == c.id).scalar() or 0
        customers = db.query(func.count(Customer.id)).filter(Customer.company_id == c.id).scalar() or 0
        employees = db.query(func.count(CompanyMember.id)).filter(CompanyMember.company_id == c.id).scalar() or 0
        done = (
            db.query(func.count(Lead.id))
            .filter(Lead.company_id == c.id, Lead.status == LeadStatus.done)
            .scalar()
            or 0
        )
        rows.append(
            {
                "id": c.id,
                "name": c.name,
                "slug": c.slug,
                "is_active": c.is_active,
                "owner_name": owner.full_name if owner else "—",
                "owner_email": owner.email if owner else "—",
                "leads_total": leads,
                "leads_done": done,
                "customers_total": customers,
                "employees_total": employees,
                "modules": f"З:{int(c.module_leads)} CRM:{int(c.module_crm)} К:{int(c.module_catalog)} QR:{int(c.module_qr)}",
                "created_at": c.created_at.isoformat(),
            }
        )
    return {
        "columns": ["ID", "Компания", "Slug", "Владелец", "Email владельца", "Заявок", "Выполнено", "Клиентов", "Сотрудников", "Модули", "Активна"],
        "rows": rows,
    }


@admin_router.get("/employees")
def admin_report_employees(
    company_id: int | None = Query(None),
    is_active: str | None = Query(None),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    q = db.query(CompanyMember)
    if company_id:
        q = q.filter(CompanyMember.company_id == company_id)
    if is_active in ("true", "1"):
        q = q.filter(CompanyMember.is_active == True)
    elif is_active in ("false", "0"):
        q = q.filter(CompanyMember.is_active == False)
    members = q.order_by(CompanyMember.id.desc()).limit(1000).all()
    rows = []
    for m in members:
        u = db.query(User).filter(User.id == m.user_id).first()
        c = db.query(Company).filter(Company.id == m.company_id).first()
        if not u or not c:
            continue
        rows.append(
            {
                "id": m.id,
                "full_name": u.full_name,
                "email": u.email,
                "company_name": c.name,
                "job_title": m.job_title or u.job_title or "—",
                "role": m.role,
                "is_active": m.is_active,
                "perm_leads": m.perm_leads,
                "perm_crm": m.perm_crm,
                "perm_catalog": m.perm_catalog,
                "created_at": m.created_at.isoformat(),
            }
        )
    return {
        "columns": ["ID", "Сотрудник", "Email", "Компания", "Должность", "Роль", "Заявки", "CRM", "Каталог", "Активен"],
        "rows": rows,
    }


@admin_router.get("/leads")
def admin_report_leads(
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    status: str | None = Query(None),
    source: str | None = Query(None),
    company_id: int | None = Query(None),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    df, dt, st, src = _filter_params(date_from, date_to, status, source)
    leads = _admin_leads(db, df, dt, st, src, company_id)
    company_map = {c.id: c.name for c in db.query(Company).all()}
    return {
        "columns": ["ID", "Компания", "Клиент", "Телефон", "Статус", "Причина отмены", "Источник", "Комментариев", "Создана", "Сообщение"],
        "rows": [
            {
                "id": l.id,
                "company_name": company_map.get(l.company_id, f"#{l.company_id}"),
                "client_name": l.client_name,
                "client_phone": l.client_phone or "—",
                "status_label": status_label(l.status),
                "cancel_reason": l.cancel_reason or "—",
                "source_label": source_label(l.source),
                "comments_count": len(l.comments or []),
                "created_at": l.created_at.isoformat(),
                "message": l.message or "",
            }
            for l in leads
        ],
    }


@admin_router.get("/export.xlsx")
def admin_export_xlsx(
    report: str = Query("summary"),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    status: str | None = Query(None),
    source: str | None = Query(None),
    company_id: int | None = Query(None),
    is_active: str | None = Query(None),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    df, dt, _, _ = _filter_params(date_from, date_to, None, None)
    period = f"{df.strftime('%d.%m.%Y') if df else '—'} — {dt.strftime('%d.%m.%Y') if dt else '—'}"
    meta = [f"Платформа ./dot", f"Период: {period}"]

    if report == "owners":
        data = admin_report_owners(is_active, admin, db)
        headers = data["columns"]
        rows = [
            [
                r["id"], r["full_name"], r["email"], r["companies_count"],
                r["companies_active"], r["leads_total"],
                "Да" if r["is_online"] else "Нет",
                fmt_dt(datetime.fromisoformat(r["created_at"])),
            ]
            for r in data["rows"]
        ]
        title = "Владельцы компаний"
        filename = "admin_owners.xlsx"
    elif report == "companies":
        data = admin_report_companies(is_active, admin, db)
        headers = data["columns"]
        rows = [
            [
                r["id"], r["name"], r["slug"], r["owner_name"], r["owner_email"],
                r["leads_total"], r["leads_done"], r["customers_total"],
                r["employees_total"], r["modules"], "Да" if r["is_active"] else "Нет",
            ]
            for r in data["rows"]
        ]
        title = "Компании платформы"
        filename = "admin_companies.xlsx"
    elif report == "employees":
        data = admin_report_employees(company_id, is_active, admin, db)
        headers = data["columns"]
        rows = [
            [
                r["id"], r["full_name"], r["email"], r["company_name"], r["job_title"],
                r["role"], "Да" if r["perm_leads"] else "Нет",
                "Да" if r["perm_crm"] else "Нет", "Да" if r["perm_catalog"] else "Нет",
                "Да" if r["is_active"] else "Нет",
            ]
            for r in data["rows"]
        ]
        title = "Сотрудники компаний"
        filename = "admin_employees.xlsx"
    elif report == "leads":
        data = admin_report_leads(date_from, date_to, status, source, company_id, admin, db)
        headers = data["columns"]
        rows = [
            [
                r["id"], r["company_name"], r["client_name"], r["client_phone"],
                r["status_label"], r["cancel_reason"], r["source_label"], r["comments_count"],
                fmt_dt(datetime.fromisoformat(r["created_at"])), r["message"],
            ]
            for r in data["rows"]
        ]
        title = "Заявки платформы"
        filename = "admin_leads.xlsx"
    else:
        summary = admin_report_summary(date_from, date_to, admin, db)
        headers = ["Показатель", "Значение"]
        k = summary["kpis"]
        rows = [
            ["Пользователей", k["users_total"]],
            ["Активных пользователей", k["users_active"]],
            ["Компаний", k["companies_total"]],
            ["Активных компаний", k["companies_active"]],
            ["Сотрудников (участников)", k["employees_total"]],
            ["Клиентов CRM", k["customers_total"]],
            ["Заявок за период", k["total"]],
            ["Новых заявок", k["new"]],
            ["Отработано", k["processed"]],
            ["Выполнено", k["done"]],
            ["Доля выполненных, %", k["completion_rate"]],
        ]
        for item in summary["by_status"]:
            rows.append([f"Статус: {item['status']}", item["count"]])
        title = "Сводка платформы"
        filename = "admin_summary.xlsx"

    buf = build_xlsx(title, headers, rows, sheet_name=report, meta_lines=meta)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
