import json
import os
from dotenv import load_dotenv
from utils.workspace import resolve_workspace_dir, resolve_systemdata_path
import utils.page_components as page_components
import asyncio
import logging
from utils.log_level import from_env as _log_level

load_dotenv()

workspaceDir = resolve_workspace_dir()

logging.basicConfig(
    level=_log_level(),
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)
logger.setLevel(_log_level())

logging.getLogger('playwright').setLevel(logging.INFO)
logging.getLogger('asyncio').setLevel(logging.INFO)

SESSION_FILE = os.path.join(workspaceDir, "Data", "session.json")
SYSTEMDATA_FILE = resolve_systemdata_path(workspaceDir)

async def save_session(page):
    await page.context.storage_state(path=SESSION_FILE)


async def load_session(page):
    if os.path.exists(SESSION_FILE):
        with open(SESSION_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
        await page.context.add_cookies(state.get("cookies", []))


async def is_logged_in(page):
    return await page.locator("text= Find An Application").is_visible()


async def login_if_needed(page, system_name, environment):
    """Log in only if necessary, using JSON for URLs and .env for credentials."""
    with open(SYSTEMDATA_FILE, "r", encoding="utf-8-sig") as file:
        system_data = json.load(file)
    system_data = system_data["systems"].get(system_name, {}).get(environment, {})
    if not system_data:
        raise ValueError(f"Login data for system '{system_name}' in environment '{environment}' not found.")
    base_url = system_data["base_url"]
    login_page_name = system_data["loginPage"]
    landing_page_name = system_data["landingPage"]
    logger.info(f"base_url : {base_url}")
    logger.info(f"login_page_name : {login_page_name}")
    logger.info(f"landing_page_name : {landing_page_name}")
    username = os.getenv(system_data["username_env"])
    password = os.getenv(system_data["password_env"])
    logger.info(f"username : {username}")
    if not base_url or not username or not password:
        raise ValueError(f"Missing credentials or URL for {system_name} in {environment}.")
    with open(os.path.join(workspaceDir, "Pages", system_name, f"{login_page_name}.json"), "r", encoding="utf-8-sig") as loginFile:
        login_page = json.load(loginFile)
    with open(os.path.join(workspaceDir, "Pages", system_name, f"{landing_page_name}.json"), "r", encoding="utf-8-sig") as landingFile:
        landing_page = json.load(landingFile)
    # the shared components the login and landing pages use (utils/page_components.py)
    lookup = page_components.file_lookup(page_components.folder_paths(os.path.join(workspaceDir, "Pages", system_name)))
    login_page = page_components.expand(login_page, lookup)
    landing_page = page_components.expand(landing_page, lookup)
    fields = login_page["fields"]
    landFields = landing_page["fields"]
    loginPath = login_page['path']
    loginDirect = login_page['direct']
    loginType = ""
    try:
        loginType = login_page['loginType']
    except:
        logger.info("No Login Type")
    await load_session(page)
    if await is_logged_in(page):
        return base_url
    if loginType == "urlEmbed":
        await page.goto(base_url)
        logger.info("Used http_credentials via browser context for urlEmbed")
    else:
        try:
            logger.info(f"Login Page: {login_page}")
            if loginDirect:
                await page.goto(f"{loginPath}")
            else:
                await page.goto(f"{base_url}{loginPath}")
            if landFields["login"] == "":
                logger.info("No Landing Screen Login Button")
            else:
                await page.locator(landFields["login"]).click()
            await asyncio.sleep(2)  # time.sleep would stop the event loop (and Playwright) for those 2 s
            if await is_logged_in(page):
                return base_url
            await page.locator(fields["username"]).fill(username)
            await page.locator(fields["password"]).fill(password)
            await page.locator(fields["submit"]).click()
            logger.info("Login")
            if landFields["login"] == "":
                logger.info("No Landing Screen Login Button")
            else:
                await page.locator(landFields["login"]).click()
        except Exception as e:
            logger.error(f"Already logged in \n error: {e}")
    await save_session(page)
    return base_url