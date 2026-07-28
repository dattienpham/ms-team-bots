"""SharePoint setup script — chạy 1 lần để lấy refresh_token và verify access.

Dùng SharePoint Delegated permission 'AllSites.Read' — không cần admin consent.
Gọi SharePoint REST API (không phải Graph API).

Usage:
    uv run python scripts/sharepoint_setup.py

Yêu cầu:
    - GRAPH_CLIENT_ID và GRAPH_TENANT_ID đã có trong .env
    - Azure AD App đã có permission: SharePoint > AllSites.Read (Delegated)
    - Account login phải có quyền đọc site NewOceanISDocuments
"""
import asyncio
import os
import webbrowser
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID     = os.environ["GRAPH_CLIENT_ID"]
TENANT_ID     = os.environ["GRAPH_TENANT_ID"]
TENANT_DOMAIN = os.getenv("SHAREPOINT_TENANT_DOMAIN", "newoceanis.sharepoint.com")
SITE_NAME     = os.getenv("SHAREPOINT_SITE_NAME", "NewOceanISDocuments")
LIBRARY_NAME  = os.getenv("SHAREPOINT_LIBRARY_NAME", "HR")

SITE_URL   = f"https://{TENANT_DOMAIN}/sites/{SITE_NAME}"
API_BASE   = f"{SITE_URL}/_api"
RESOURCE   = f"https://{TENANT_DOMAIN}"
SCOPE      = f"https://{TENANT_DOMAIN}/AllSites.Read offline_access"
REDIRECT   = "https://login.microsoftonline.com/common/oauth2/nativeclient"
TOKEN_URL  = f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token"
AUTH_URL   = f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/authorize"


# ─── Auth ────────────────────────────────────────────────────────────────────

def build_auth_url() -> str:
    return AUTH_URL + "?" + urlencode({
        "client_id":     CLIENT_ID,
        "response_type": "code",
        "redirect_uri":  REDIRECT,
        "scope":         SCOPE,
        "response_mode": "query",
    })


async def exchange_code(code: str) -> dict:
    async with httpx.AsyncClient() as c:
        r = await c.post(TOKEN_URL, data={
            "client_id":    CLIENT_ID,
            "grant_type":   "authorization_code",
            "code":         code,
            "redirect_uri": REDIRECT,
            "scope":        SCOPE,
        })
        r.raise_for_status()
        return r.json()


# ─── SharePoint REST API ──────────────────────────────────────────────────────

def _headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json;odata=verbose",
    }


async def get_site_info(token: str) -> dict:
    url = f"{API_BASE}/site"
    async with httpx.AsyncClient() as c:
        r = await c.get(url, headers=_headers(token))
        r.raise_for_status()
        return r.json()["d"]


async def get_libraries(token: str) -> list[dict]:
    # BaseTemplate 101 = Document Library
    url = f"{API_BASE}/web/lists?$filter=BaseTemplate eq 101&$select=Title,Id"
    async with httpx.AsyncClient() as c:
        r = await c.get(url, headers=_headers(token))
        r.raise_for_status()
        return r.json()["d"]["results"]


async def get_library_id(token: str) -> str:
    libs = await get_libraries(token)

    print("\nDanh sách Document Libraries trong site:")
    for lib in libs:
        marker = " ← TARGET" if lib["Title"] == LIBRARY_NAME else ""
        print(f"  - {lib['Title']} (id: {lib['Id']}){marker}")

    target = next((l for l in libs if l["Title"] == LIBRARY_NAME), None)
    if not target:
        names = [l["Title"] for l in libs]
        raise ValueError(
            f"Không tìm thấy library '{LIBRARY_NAME}'. "
            f"Libraries hiện có: {names}"
        )
    return target["Id"]


async def list_files(token: str, library_id: str) -> None:
    url = (
        f"{API_BASE}/web/lists(guid'{library_id}')/items"
        "?$select=FileLeafRef,FileRef,File_x0020_Size"
        "&$filter=FSObjType eq 0"  # 0 = file, 1 = folder
        "&$top=20"
    )
    async with httpx.AsyncClient() as c:
        r = await c.get(url, headers=_headers(token))
        r.raise_for_status()
        items = r.json()["d"]["results"]

    print(f"\nFiles trong library '{LIBRARY_NAME}' (tối đa 20):")
    for item in items:
        name = item.get("FileLeafRef", "")
        size = item.get("File_x0020_Size", 0)
        print(f"  - {name} ({int(size or 0):,} bytes)")
    if not items:
        print("  (trống hoặc không có quyền đọc)")


# ─── Main ────────────────────────────────────────────────────────────────────

async def main():
    print("=" * 60)
    print("SharePoint Setup — PolicyBot")
    print("=" * 60)
    print(f"\nClient ID : {CLIENT_ID}")
    print(f"Tenant ID : {TENANT_ID}")
    print(f"Site URL  : {SITE_URL}")
    print(f"Library   : {LIBRARY_NAME}")
    print(f"Scope     : {SCOPE}")

    # Step 1: Login
    print("\n[1/4] Mở browser để login...")
    url = build_auth_url()
    print(f"URL: {url}\n")
    webbrowser.open(url)

    print("Sau khi login, browser redirect đến URL dạng:")
    print("  https://login.microsoftonline.com/common/oauth2/nativeclient?code=XXXXX")
    print("\nCopy toàn bộ URL đó paste vào đây:")
    redirect_url = input(">>> ").strip()

    if "code=" not in redirect_url:
        raise ValueError("Không tìm thấy 'code=' trong URL. Thử lại.")
    code = redirect_url.split("code=")[1].split("&")[0]

    # Step 2: Exchange tokens
    print("\n[2/4] Đang lấy tokens...")
    tokens = await exchange_code(code)
    access_token   = tokens["access_token"]
    refresh_token  = tokens.get("refresh_token", "")

    if refresh_token:
        print("✓ access_token OK")
        print("✓ refresh_token OK (hiệu lực 90 ngày)")
    else:
        print("⚠  Không có refresh_token — kiểm tra lại scope 'offline_access'")

    # Step 3: Site info
    print("\n[3/4] Đang verify quyền truy cập site...")
    site = await get_site_info(access_token)
    print(f"✓ Site: {site.get('Url', SITE_URL)}")

    # Step 4: Library ID + list files
    print(f"\n[4/4] Đang tìm library '{LIBRARY_NAME}'...")
    library_id = await get_library_id(access_token)
    print(f"✓ Library ID: {library_id}")

    await list_files(access_token, library_id)

    # Output
    print("\n" + "=" * 60)
    print("THÊM CÁC DÒNG SAU VÀO .env:")
    print("=" * 60)
    print(f"SHAREPOINT_LIBRARY_ID={library_id}")
    print(f"SHAREPOINT_REFRESH_TOKEN={refresh_token}")
    print("=" * 60)
    print("\n⚠  Refresh token expire sau 90 ngày.")
    print("   Chạy lại script này nếu gặp lỗi 401 Unauthorized.\n")


if __name__ == "__main__":
    asyncio.run(main())
