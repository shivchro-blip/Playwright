from utils.dictionary import Dictionary
import utils.action_helper as ActionHelper
from utils.errors import addFail, addWarn, allure_step, attach_allure_failure_details
import asyncio
import logging
from utils.log_level import from_env as _log_level
from utils.date_value import months_to, parse_date_value
import re
import json
import pytest
from playwright.async_api import  Page,expect, async_playwright, Playwright
from playwright.async_api import Error as PlaywrightError
import warnings

import os

dictionary = Dictionary()
logging.basicConfig(
    level=_log_level(),
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)
logger.setLevel(_log_level())

logging.getLogger('playwright').setLevel(logging.INFO)
logging.getLogger('asyncio').setLevel(logging.INFO)

def _root(page, action):
    """Where an action that looks its field up again searches: the field's container ("within") or the page."""
    within = action.get("within")
    return page.locator(within).first if within else page


async def fillAction(page, dictionaryContext, element, action, target):
    try:
        value = action.get("value", "")
        oldValue = value
        await expect(element).to_be_visible()

        if "|" in value:
            parts = value.split('|')
            tempVal = []
            for part in parts:
                p = part.strip()
                if p.startswith("ENV."):
                    tempVal.append(os.getenv(p.replace("ENV.", "").strip(), ""))
                elif p.startswith("DICT."):
                    tempVal.append(dictionaryContext.get(p.replace("DICT.", "").strip()))
                else:
                    tempVal.append(p)
            value = " ".join([v for v in tempVal if v is not None]).strip()

        else:
            if isinstance(value, str) and value.startswith("ENV."):
                value = os.getenv(value.replace("ENV.", "").strip(), "")
                if value == "":
                    await attach_allure_failure_details(page, action=action, name="Fill Action Failure - ENV Var is Blank")
            elif isinstance(value, str) and value.startswith("DICT."):
                value = dictionaryContext.get(value.replace("DICT.", "").strip())
                if value == "":
                    await attach_allure_failure_details(page, action=action, name="Fill Action Failure - Dictionary Var is Blank")

        if action.get("typeKeys") and value:
            # a box whose page reacts to key presses (a split SSN, a masked phone): fill() sets the value without them
            await element.fill("")
            await element.press_sequentially(str(value), delay=40)
        else:
            await element.fill(value)

        if "ENV." not in oldValue:
            logger.info(f"Filled '{target}' with '{value}'")
        else:
            logger.info(f"Filled '{target}' from ENV Variable: '{oldValue}'")
    except Exception as e:
        if "DICT." in value:
            logger.error(f"Current Dictionary values : {dictionaryContext.dump()}")
        await attach_allure_failure_details(page, action=action, name="Fill Action Failure")
        await addFail(f"Fill action failed for element {element}: {e}")

async def clickAction(page,dictionaryContext, element, target, waitForNewTab=False, focus=False, request=None):
    context = page.context
    await asyncio.sleep(.5)
    if waitForNewTab:
        try:
            new_page = asyncio.create_task(context.wait_for_event("page", timeout=3000))
        except TimeoutError:
            new_page = None
    try:
        await expect(element).to_be_visible()
        if focus:
            logger.info(f"FOCUSING ELEMENT - {element}")
            await element.focus()
            await asyncio.sleep(3)

        if request != None:
            responseURL, key = request.split("|", 1)
            await saveResponse(page,element, responseURL,key, dictionaryContext)

        if not request:
            await element.click()
        await asyncio.sleep(1)
    except Exception as e:
        await attach_allure_failure_details(page, name="Click Action Failure")
        await addFail(f"Click action failed for element {element}: {e}")
    try:
        new_page = await new_page
    except Exception:
        new_page = None
    if new_page is not None:
        page = new_page
    logger.info(f"Clicked '{target}'")
    return page

async def muidateAction(page, dictionaryContext, element, action, target):
    """Pick a date in a Material UI calendar popup: open it from the field, page to the month, click the day.
    The value is MM/DD/YYYY, YYYY-MM-DD, today or +30d / -7d; "picker" on the field is the locator of the
    button that opens the calendar (default: the date button next to the input)."""
    try:
        raw = action.get("value")
        if isinstance(raw, str) and raw.startswith("ENV."):
            raw = os.getenv(raw[4:].strip(), "")
        elif isinstance(raw, str) and raw.startswith("DICT."):
            raw = dictionaryContext.get(raw[5:].strip())
        wanted = parse_date_value(raw)

        opener = None
        if action.get("picker"):
            opener = page.locator(action["picker"]).first
        else:
            for levels in range(1, 7):  # climb until a date button sits next to the input
                scope = element.locator("xpath=" + "/".join([".."] * levels))
                found = scope.locator("button[aria-label*='date' i]")
                if await found.count():
                    opener = found.first
                    break
        if opener is None:
            raise ValueError(f"No calendar button found next to '{target}'; set \"picker\" on the field.")
        await opener.click()

        header = page.locator("[class*='CalendarHeader-label']:visible").first
        await header.wait_for(state="visible", timeout=10000)
        for _ in range(60):
            offset = months_to(await header.inner_text(), wanted)
            if offset == 0:
                break
            before = await header.inner_text()
            name = "Next month" if offset > 0 else "Previous month"
            await page.locator(f"button[aria-label='{name}']:visible").first.click()
            await expect(header).not_to_have_text(before, timeout=5000)
        else:
            raise ValueError(f"Could not reach {wanted:%B %Y} in the calendar.")
        day = page.locator(f"button[class*='Day-root']:not([class*='OutsideMonth']):visible:text-is('{wanted.day}')")
        await day.first.click()
        logger.info(f"Picked {wanted:%m/%d/%Y} in '{target}'")
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="Date Picker Failure")
        await addFail(f"Date picker action failed for '{target}': {e}")

async def kendodateAction(page,element,locator):
    try:
        await page.evaluate(f'document.getElementById("{locator}").value = "01/01/2000"')
        await asyncio.sleep(2)
    except Exception as e:
        await addFail(f"KendoDate action failed for element {element}: {e}")

async def setCheckedAction(page, element, locator):
    try:
        await page.evaluate(f'document.querySelector("{locator}").checked = true')
        await asyncio.sleep(1)
    except Exception as e:
        await addFail(f"SetChecked action failed for element {element}: {e}")

async def checkAction(page, element, target):
    try:
        await element.check()
        logger.info(f"Checked '{target}'")
    except Exception as e:
        await attach_allure_failure_details(page, name="Check Action Failure")
        await addFail(f"Check action failed for element {element}: {e}")

async def hoverAction(page, element, target):
    try:
        await page.wait_for_timeout(500)
        await element.hover()
        logger.info(f"Hovered over '{target}'")
    except Exception as e:
        await attach_allure_failure_details(page, name="Hover Action Failure")
        await addFail(f"Hover action failed for element {element}: {e}")

async def dblclickAction(page, element, target):
    try:
        await element.dblclick()
        logger.info(f"Double-clicked '{target}'")
    except Exception as e:
        await attach_allure_failure_details(page, name="Double-Click Action Failure")
        await addFail(f"Double-click action failed for element {element}: {e}")

async def selectAction(page, dictionaryContext, element ,action, target, waitForNewTab):
    context = page.context
    await asyncio.sleep(.5)
    if waitForNewTab:
        try:
            new_page = asyncio.create_task(context.wait_for_event("page", timeout=3000))
        except TimeoutError:
            new_page = None
    try:
        value = action.get("value", "")
        several = isinstance(value, list)
        if several:  # a <select multiple>: every option in the list
            await element.select_option([str(v) for v in value])
            logger.info(f"Selected {value} for '{target}'")
            value = ""
        
        # pipe-joined parts with ENV / DICT tokens
        if "|" in value:
            parts = value.split('|')
            out = []
            for part in parts:
                p = part.strip()
                if p.startswith("ENV."):
                    out.append(os.getenv(p.replace("ENV.", "").strip(), ""))
                elif p.startswith("DICT."):
                    out.append(dictionaryContext.get(p.replace("DICT.", "").strip()))
                else:
                    out.append(p)
            value = " ".join([v for v in out if v is not None]).strip()

        if isinstance(value, str) and value.startswith("ENV."):
            value = os.getenv(value.replace("ENV.", "").strip(), "")
        elif isinstance(value, str) and value.startswith("DICT."):
            value = dictionaryContext.get(value.replace("DICT.", "").strip())

        if several:
            pass
        elif value.startswith("index="):
            idx = int(value.replace("index=", "").strip())
            await element.select_option(index=idx)
        else:
            await element.select_option(value)
            logger.info(f"Selected '{value}' for '{target}'")
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="Select Action Failure")
        await addFail(f"Select action failed for element {element}: {e}")
    try:
        new_page = await new_page
    except Exception:
        new_page = None
    if new_page is not None:
        page = new_page
    return page

DROPDOWN_POPUP = "[role='listbox']:visible"


async def dropdownAction(page, dictionaryContext, element, action, target):
    """A dropdown that is not a <select>: Kendo DropDownList / ComboBox / AutoComplete / MultiSelect, Angular
    Material mat-select, any role="combobox". The options are in a popup the library puts at the end of the page,
    so they are found by role (listbox / option) on the page. A box you type in (ComboBox, AutoComplete,
    MultiSelect) is typed to filter, then the option is clicked; any other is opened with a click.
    The value is the option's text (exact, else the first containing it), "index=N", ENV.NAME or DICT.KEY;
    several options (MultiSelect, mat-select multiple) as "A|B" or a list."""
    try:
        raw = action.get("value")
        values = raw if isinstance(raw, list) else ("" if raw is None else str(raw)).split("|")
        picked = []
        for value in values:
            value = "" if value is None else str(value).strip()
            if value.startswith("ENV."):
                value = os.getenv(value[4:].strip(), "")
            elif value.startswith("DICT."):
                value = str(dictionaryContext.get(value[5:].strip()) or "")
            if value:
                picked.append(value)
        if not picked:
            raise ValueError(f"'{target}' is a dropdown: the step must give the option's text (or index=N)")
        await expect(element).to_be_visible()
        typed = await element.evaluate("e => e.tagName === 'INPUT'")
        listbox = page.locator(DROPDOWN_POPUP).last
        for value in picked:
            if not await listbox.is_visible():
                if typed:  # the box filters the list as the text is typed
                    await element.fill("")
                    if not value.startswith("index="):
                        await element.press_sequentially(value, delay=30)
                else:
                    await element.click()
                try:
                    await listbox.wait_for(state="visible", timeout=3000)
                except PlaywrightError:  # some open only from the keyboard (the WAI-ARIA combobox key)
                    await element.press("Alt+ArrowDown")
                    await listbox.wait_for(state="visible", timeout=10000)
            options = listbox.locator("[role='option']")
            if value.startswith("index="):
                option = options.nth(int(value[6:].strip()))
            else:
                exact = options.filter(has_text=re.compile(rf"^\s*{re.escape(value)}\s*$"))
                option = exact.first if await exact.count() else options.filter(has_text=value).first
            await option.click()
            logger.info(f"Picked '{value}' in '{target}'")
        if await listbox.is_visible():  # a multiple choice list stays open: close it
            await element.press("Escape")
            await expect(listbox).to_be_hidden(timeout=5000)
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="Dropdown Action Failure")
        await addFail(f"Dropdown action failed for element {element}: {e}")


async def typeNumberAction(page, dictionaryContext, element, action, target):
    """A "type": "number" field. With no value (null and no autoGen) the box is left as it is, so a value the page
    already shows is kept. A component that wraps its box (a kendo-numerictextbox) is typed into through the input
    inside it."""
    value = action.get("value")
    if value is None or not str(value).strip():
        logger.info(f"'{target}' has no value in the test: left as it is")
        return
    box = element
    try:
        tag = await element.evaluate("e => e.tagName.toLowerCase()")
        if tag not in ("input", "textarea"):
            box = element.locator("input").first
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="Number Action Failure")
        await addFail(f"Number action failed for element {element}: {e}")
        return
    await fillAction(page, dictionaryContext, box, {**action, "value": str(value)}, target)


async def numberAction(page, element, value):
    try:
        await element.press(value)
    except Exception as e:
        await attach_allure_failure_details(page, name="Number Action Failure")
        await addFail(f"Number action failed for element {element}: {e}")

async def sladocumentAction(action, page, element):
    try:
        value = action.get("value", "").replace("\\", "/")
        rows = await page.query_selector_all("tr button[alt='Click to upload file']")
        for row in range(0, len(rows)):
            await page.wait_for_timeout(1000)
            async with page.expect_file_chooser() as fc_info:
                rowsButton = page.locator("tr button[alt='Click to upload file']").nth(row)
                await rowsButton.click()
                file_chooser = await fc_info.value
                await page.wait_for_timeout(1000)
                await file_chooser.set_files(value)
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="SLA Document Action Failure")
        await addFail(f"SLA Document upload failed for element {element}: {e}")

async def correctionDocumentAction(action, page, element):
    try:
        errorSelectLocator = "select[id='docErrorSelectId']"
        listLocator = "select[id='docErrorSelectId'] option"
        documentTypeLocator = "select[id='extraDocumentSelectId']"

        fileUploadLocator = action.get("locator")

        errorSelect = page.locator(errorSelectLocator)
        optionList = page.locator(listLocator)
        documentTypeSelect = page.locator(documentTypeLocator)

        count = await optionList.count()
        value = action.get("value", "").replace("\\", "/")

        for i in range(count):
            await expect(errorSelect).to_be_visible()
            await errorSelect.select_option(index=i)

            await expect(documentTypeSelect).to_be_visible()
            await documentTypeSelect.select_option(index=i)

            await asyncio.sleep(3)
            await page.wait_for_timeout(1000)
            async with page.expect_file_chooser() as fc_info:
                await page.click(fileUploadLocator)
                file_chooser = await fc_info.value
                await page.wait_for_timeout(1000)
                await file_chooser.set_files(value)
            await asyncio.sleep(5)
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="Correction Document Action Failure")
        await addFail(f"Correction Document upload failed for element {element}: {e}")

async def documentAction(action, page, element):
    try:
        value = action.get("value", "").replace("\\", "/")
        await asyncio.sleep(3)
        await page.wait_for_timeout(1000)
        await element.set_input_files(value)
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="Document Action Failure")
        await addFail(f"Document upload failed for element {element}: {e}")


VISIBLE_IDS = "els => els.map(e => [e.id || '', !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)])"


async def _upload_through(page, button, value):
    async with page.expect_file_chooser() as fc_info:
        await button.click()
        file_chooser = await fc_info.value
        await page.wait_for_timeout(1000)
        await file_chooser.set_files(value)


async def _upload_to_each(page, action, value):
    """A field with "all": true: the file goes through every visible button the locator finds (each document row of
    an upload table, whatever the rows are called). The buttons are read first and held by their id, so a row
    that changes once its file is in does not move the others."""
    matches = _root(page, action).locator(action.get("locator"))
    found = await matches.evaluate_all(VISIBLE_IDS)
    shown = [(i, eid) for i, (eid, visible) in enumerate(found) if visible]
    if not shown:
        raise ValueError(f"no visible element matches {action.get('locator')!r}")
    ids = [eid for _, eid in shown]
    for i, eid in shown:
        if eid and ids.count(eid) == 1:
            quoted = eid.replace("\\", "\\\\").replace("'", "\\'")
            button = _root(page, action).locator(f"[id='{quoted}']").first
        else:
            button = matches.nth(i)
        await page.wait_for_timeout(1000)
        await _upload_through(page, button, value)
        logger.info(f"fileChooserDocumentAction - uploaded through {eid or f'match {i}'}")
    return len(shown)


async def fileChooserDocumentAction(action, page, element):
    try:
        value = action.get("value", "").replace("\\", "/")
        if action.get("all"):
            count = await _upload_to_each(page, action, value)
            logger.info(f"fileChooserDocumentAction - {count} file(s) set - COMPLETE")
            return
        logger.info(f"fileChooserDocumentAction - value: {value}")
        locator = action.get("locator")
        logger.info(f"fileChooserDocumentAction - locator: {locator}")
        try:
            index = action.get("index")
            if (index == None):
                index = 0
            logger.info(f"fileChooserDocumentAction - index: {index}")
        except:
            index = 0
            logger.info(f"No Index on fileChooserDocumentAction")
        await page.wait_for_timeout(1000)
        
        logger.info(f"fileChooserDocumentAction - page.expect_file_chooser")
        async with page.expect_file_chooser() as fc_info:
            button = _root(page, action).locator(locator).nth(int(index))
            logger.info(f"fileChooserDocumentAction - clicking button: {button}")
            await button.click()
            file_chooser = await fc_info.value
            await page.wait_for_timeout(1000)
            logger.info(f"fileChooserDocumentAction - set files: ")
            await file_chooser.set_files(value)
            logger.info(f"fileChooserDocumentAction - files set - COMPLETE: ")
    except Exception as e:
        await attach_allure_failure_details(page, action=action, name="File Chooser Document Action Failure")
        await addFail(f"File Chooser Document Document upload failed for element {element}: {e}")

def _no_saved_value(name, purpose):
    return (f"Nothing to {purpose}: DICT.{name} has no saved value. "
            "Run the step that saves it first, or enter it in the paused panel and retry.")


async def fillFromDictionaryAction(page, dictionaryContext, action,element,target):
    fieldName = action.get("field")
    variable = action.get("value")
    fillValue = dictionaryContext.get(variable)
    if not fillValue:
        await addFail(_no_saved_value(variable, f"fill {fieldName}"))
    try:
        await element.fill(fillValue)
        logger.info(f"Filled '{target}' from dictionary with value '{fillValue}'")
    except Exception as e:
        logger.error(f"Current Dictionary values : {dictionaryContext.dump()}")
        await attach_allure_failure_details(page, action=action, name="Fill From Dictionary Action Failure")
        await addFail(f"FillFromDictionary action failed for field {fieldName}: {e}")

SAVE_REQUIRED_SECONDS = 30  # how long a required value may take to show (CUSTOMFIELD_SAVEREQUIRED)


async def _save_required(page, dictionaryContext, action, element):
    """Read the field until the regex finds the value, then save it. Nothing is clicked or reloaded. When it never
    does, the test fails here: nothing is saved, so an earlier value cannot stand in for this one."""
    variable, regex = action.get("value"), action.get("regex")
    loop = asyncio.get_running_loop()
    deadline = loop.time() + SAVE_REQUIRED_SECONDS
    shown = None  # what the field last held
    while True:
        try:
            left = max(deadline - loop.time(), 0.1)
            shown = str(await asyncio.wait_for(ActionHelper.extract_value(element), left))
        except Exception as e:  # not there yet, or redrawn while being read
            logger.info(f"saveAction: could not read '{action.get('field')}': {e!r}")
        match = re.search(regex, shown) if shown is not None else None
        if match and match.group(1):
            dictionaryContext.set(variable, match.group(1))
            logger.info(f"Extracted and saved '{match.group(1)}' to '{variable}'")
            return
        if loop.time() >= deadline:
            break
        await asyncio.sleep(0.25)
    actual = "the field could not be read" if shown is None else repr(shown[:200])
    await attach_allure_failure_details(page, action=action, name="Required Value Missing")
    await addFail(f"Required value '{variable}' was not found in '{action.get('field')}' within "
                  f"{SAVE_REQUIRED_SECONDS}s. Expected a match for {regex!r}; actual: {actual}")


async def saveAction(page, dictionaryContext, action,element, locator = None):
    logger.info(f"saveAction: - action: {action} \n- element: {element} \n- locator: {locator}")
    if action.get("required"):
        await _save_required(page, dictionaryContext, action, element)
        return
    try:
        saveValue = await ActionHelper.extract_value(element)
        logger.info(f"saveValue: {saveValue}")
        try:            
            regex = action.get("regex")
        except:
            regex = "[^]*"
        variable = action.get("value")
        if regex:
            match = re.search(regex, saveValue)
            if match:
                logger.info(f"match was found {match.group(0)}")
                result = match.group(1)
                logger.info(f" resulting regex is {result}")
                dictionaryContext.set(variable, result)
                logger.info(f"Extracted and saved '{result}' to '{variable}'")
            else:  # nothing is saved: a later DICT.<variable> stops the test there
                logger.warning(f"saveAction: the regex {regex!r} found nothing in {saveValue!r}; "
                               f"nothing was saved to '{variable}'")
        else:
            logger.info("No regex provided; skipping extraction")
            saveValue = saveValue.replace("Application ID:", "").strip()
            if "EXQ-" in saveValue:
                saveValue = saveValue.replace("EXQ-", "").strip()
            if "PIN:" in saveValue:
                saveValue = saveValue.split(':')[1]
            dictionaryContext.set(variable, saveValue)
            logger.info(f"Saved '{saveValue}' to '{variable}'")
    except Exception as e:
        try:
            saveValue = saveValue.replace("Application ID:", "").strip()
            if "EXQ-" in saveValue:
                saveValue = saveValue.replace("EXQ-", "").strip()
            dictionaryContext.set(variable, saveValue)
            logger.info(f"Saved '{saveValue}' to '{variable}'")
        except Exception as e:
            await attach_allure_failure_details(page, action=action, name="Save Action Failure")
            await addFail(f"Save action failed for element {element}: {e}")

async def waitForContainsAction(action, dictionaryContext, element, page):
    found = False
    contains = action.get("contains")
    # with no saved value nothing can ever match: fail here, so a paused run can ask for it
    if all(val.startswith("DICT.") and not dictionaryContext.get(val[5:].strip()) for val in contains):
        await addFail(f"Nothing to wait for: {', '.join(contains)} has no saved value. "
                      "Run the step that saves it first, or enter it in the paused panel and retry.")
    for _ in range(10):
        if found:
            break
        try:
            for val in contains:
                try:
                    if "DICT." in val:
                        strippedValue = val.replace("DICT.", "").strip()
                        val = dictionaryContext.get(strippedValue)
                    await expect(element).to_contain_text(val)
                    found = True
                    break
                except:
                    continue
            if not found:
                raise Exception(f"Contains failed: {contains} - val: {val}")
        except Exception as e:
            await page.reload()
    if not found:
        await attach_allure_failure_details(page, action=action, name="Wait For Contains Action Failure")
        logger.error(f"Contains '{contains}' not found on element: {element} - Done waiting")

async def waitWhileLoadingAction(action,element, page):
    timeout = 30
    end_time = asyncio.get_event_loop().time() + timeout
    logger.info(f"waitWhileLoadingAction - element: {element} - action: {action}")
    while True:
        count = await element.count()
        logger.info(f"waitWhileLoadingAction - count: {count}")
        if count == 0:
            return
        
        logger.info(f"waitWhileLoadingAction - asyncio.get_event_loop().time():  {asyncio.get_event_loop().time()}  ?=? end_time:  {end_time}")
        if asyncio.get_event_loop().time() > end_time:
            raise TimeoutError(f"Still loading after {timeout}s")
        await asyncio.sleep(0.25)

# the boxes whose value can be the text of a cell: not the tick boxes, radios and buttons a row or a header carries
TEXT_BOXES = ("textarea:visible, input:visible:not([type=checkbox]):not([type=radio]):not([type=button])"
              ":not([type=submit]):not([type=reset]):not([type=image]):not([type=file])")


async def _value_box(element):
    """The box whose value confirm text reads: the element itself, or the text box inside an element that shows
    no text of its own (a grid cell being edited). None: read the element's text."""
    if await element.evaluate("e => e.tagName === 'INPUT' || e.tagName === 'TEXTAREA'"):
        return element
    if (await element.inner_text()).strip():
        return None
    boxes = element.locator(TEXT_BOXES)
    return boxes.first if await boxes.count() else None


async def confirmTextAction(page, dictionaryContext, action, element):
    found = False
    logger.info(f"confirmTextAction - element: {element} - action: {action}")
    contains = action.get("contains")
    if "DICT." in contains:
        strippedValue = contains.replace("DICT.", "").strip()
        contains = dictionaryContext.get(strippedValue)
    case_sensitive = action.get("caseSensitive", True)
    for _ in range(10):
        try:
            box = await _value_box(element)  # asked each time: the page may still be drawing the cell
            if box is None:
                await expect(element).to_contain_text(contains, ignore_case=not case_sensitive)
            else:  # "contains", as for text, not the whole value
                flags = 0 if case_sensitive else re.IGNORECASE
                await expect(box).to_have_value(re.compile(re.escape(contains), flags))
            found = True
            break
        except Exception as e:
            await addWarn(f"Attempt to confirm text '{contains}' in element {element} failed")

    if not found:
        await attach_allure_failure_details(page, action=action, name="Confirm Text Action Failure")
        await addFail(f"Unable to confirm text on screen: {contains}")


async def Payment(action,page):
    frame = page.frame_locator("#id_payWithConvergeFrame")

    md_card = frame.locator("md-card#id_modal")
    await md_card.wait_for(state="visible")
    await md_card.locator("#ssl_card_number").fill("4111111111111111")
    await md_card.locator("#ssl_exp_date").fill("0229")
    await md_card.locator("#ssl_cvv2cvc2").fill("6467")
    await md_card.locator("#ssl_avs_address").fill("1220 Washington Ave Austin TX")
    await md_card.locator("#ssl_avs_zip").fill("78701")
    await md_card.locator("button:has-text('Pay')").click()

async def fillDate(action,page):
    date = action.get("value")
    await page.keyboard.type(date)

async def confirmIconAction(action, dictionaryContext, element):
    found = False
    logger.info(f"confirmIconAction - element: {element} - action: {action}")
    contains = action.get("contains")
    if "DICT." in contains:
        strippedValue = contains.replace("DICT.", "").strip()
        contains = dictionaryContext.get(strippedValue)
    for _ in range(10):
        try:
            await expect(element).to_have_class(contains)
            found = True
            break
        except Exception as e:
            await addWarn(f"Attempt to confirm icon '{contains}' in element {element} failed")

    if not found:
        await attach_allure_failure_details(action=action, name="Confirm Icon Action Failure")
        await addFail(f"Unable to confirm icon on screen: {contains}")

async def waitAction(action):
    try:
        wait = int(action.get("value"))
        await asyncio.sleep(wait)
        logger.info("Wait completed")
    except (TypeError, ValueError):  # bad wait value: log and carry on (cancellation must still propagate)
        logger.error(f"Failed to wait - Action: {action}")
        await attach_allure_failure_details(page=None, action=action, name="Wait Action Failure")

async def keyboardAction(action, page):
    try:
        key = action.get("value")
        await asyncio.sleep(.5)
        await page.keyboard.press(key)
    except:
        logger.error(f"Failed to use keyboard - Action: {action}")
        await attach_allure_failure_details(page, action=action, name="Keyboard Action Failure")

async def clickElementFromList(action, page):

    try:
        locator = action["locator"]
        element = action["element"]
        
        print(f"action: {action}") 
        element = await ActionHelper.getElementFromListByElement(_root(page, action), locator, element)

        print(f"element To Click: {element}")
        await element.click()

    except:
        logger.error(f"Failed to click in Element - Action: {action}")
        await attach_allure_failure_details(page, action=action, name="Click On Element From List Action Failure")

async def clickInElementFromList(action, page):
    try:
        locator = action["locator"]
        text = action["text"]
        value = action["value"]
        actionToClick = action["actionToClick"]
        
        print(f"action: {action}") 
        element = await ActionHelper.getElementFromListByText(_root(page, action), locator, text, value)
        print(f"element: {element}")

        await ActionHelper.performElementAction(element,actionToClick)

    except:
        logger.error(f"Failed to click in Element - Action: {action}")
        await attach_allure_failure_details(page, action=action, name="Click In Element From List Action Failure")

async def saveCountAction(dictionaryContext, action, element):
    """Save how many elements the field's locator matches now (0 is fine) under the variable name."""
    count = await element.count()
    dictionaryContext.set(action.get("value"), str(count))
    logger.info(f"Saved count {count} to '{action.get('value')}'")

async def saveListAction(page, dictionaryContext, action, element): 
    logger.info(f"saveListAction: - action: {action} \n- element: {element}")
    try:
        saveValue = await ActionHelper.extract_value(element)
        logger.info(f"saveValue: {saveValue}")
        
        x = 0
        if saveValue: 
            valueList = saveValue.strip().split(" ")
            for value in valueList:
                variable = action.get("value")
                x = x + 1
                variable = f"{variable}[{x}]"
                dictionaryContext.set(variable,value) 
                logger.info(f"Saved {value} to variable '{variable}'")
    except Exception as e: 
        logger.error(f"saveListAction failed for element {element}: {e}")
        await attach_allure_failure_details(page, action=action, name="Save List Action Failure")
        await addFail(f"saveListAction failed for element {element}: {e}")

async def pauseAction(action, page):
    try:
        await page.pause()
        logger.info("Pause completed")
    except:
        logger.error(f"Failed to Pause - Action: {action}")
        await attach_allure_failure_details(page, action=action, name="Pause Action Failure")

async def searchRefresh(action, dictionaryContext, page):
    await asyncio.sleep(.5)
    try:
        found = False
        searchValue = action.get("value")
        searchFieldLocator = action.get("searchFieldLocator")
        confirmFieldLocator = action.get("confirmFieldLocator")
        searchFieldIndex = action.get("searchFieldIndex")
        confirmFieldIndex = action.get("confirmFieldIndex")
        retryCount = int(action.get("retryCount"))
        hasSearchButton = action.get("hasSearchButton")

        if hasSearchButton:
            searchButtonLocator = action.get("searchButtonFieldLocator")
            searchButtonIndex = action.get("searchButtonFieldIndex")
            searchButton = page.locator(searchButtonLocator).nth(searchButtonIndex)

        logger.info(f"Search Refresh action: {action}")

        searchField = page.locator(searchFieldLocator).nth(searchFieldIndex)
        logger.info(f"Got search field - {searchField}")


        pattern = r"DICT\.([\w]+)"
        matches = re.findall(pattern, confirmFieldLocator)

        if matches:
            for match in matches:
                value = dictionaryContext.get(match)
                if value is None:
                    logger.error(f"[EA] ERROR: Dictionary key '{match}' not found.")
                    return None
                confirmFieldLocator = confirmFieldLocator.replace(f"DICT.{match}", str(value))

        if "DICT." in searchValue:
            strippedValue = searchValue.replace("DICT.", "").strip()
            searchValue = dictionaryContext.get(strippedValue)
            if not searchValue:
                await addFail(_no_saved_value(strippedValue, "search for"))
        if "{value}" in confirmFieldLocator:  # a row field (the grid row holding a cell): the row searched for
            confirmFieldLocator = confirmFieldLocator.replace("{value}", str(searchValue).replace("'", "\\'"))

        confirmField = page.locator(confirmFieldLocator).nth(confirmFieldIndex)
        logger.info(f"Got Confirm Field - {confirmField}")

        for tryCount in range(retryCount):
            try:    
                logger.info(f"Count #{tryCount}: Try to fill - {searchValue} in field {searchField}")
                await searchField.fill(searchValue)
                if hasSearchButton:
                    await asyncio.sleep(1)
                    await searchButton.click()
                logger.info(f"Check for text {searchValue} in field: {confirmField}")
                await asyncio.sleep(3)
                await expect(confirmField).to_contain_text(searchValue)
                logger.info(f"Found")
                found = True
                break
            except:
                logger.info(f"Try #{tryCount}: Didn't confirm {searchValue}'")
                await searchField.click()
                await page.keyboard.press('Control+A') 
                await page.keyboard.press('Backspace')
                await asyncio.sleep(15)
        if not found:
            logger.error(f"Failed to searchRefresh: {searchValue} - Action: {action}")
            await attach_allure_failure_details(page, action=action, name="Search Refresh Action Failure")
            await addFail(f"searchRefresh failed")
    except Exception as e:
        logger.error(f"Failed to searchRefresh - Action: {action}")
        logger.error(f"Exception: {e}")
        await attach_allure_failure_details(page, action=action, name="Search Refresh Action Failure")
        await addFail(f"searchRefresh failed: {e}")

async def scanFile(action, element, page):
    from pywinauto import Application
    try:
        await asyncio.sleep(5)

        app = Application(backend='win32').connect(title='Select Source')
        dlg = app['Select Source']
        dlg['ListBox'].select(0)
        dlg['Select'].click()

        await asyncio.sleep(5)
        app = Application(backend='uia').connect(title='TWAIN Sample DS')
        dlg = app.window(title='TWAIN Sample DS')
        dlg.set_focus()

        # TAB 16 times + Enter (TWAIN sample dialog layout)
        dlg.type_keys('{TAB 16}{ENTER}', pause=0.05)

    except Exception as e:
        logger.error(f"Failed to scanFile - Action: {action}")
        logger.error(f"Exception: {e}")
        await attach_allure_failure_details(page, action=action, name="Scan File Action Failure")
        await addFail(f"scanFile failed: {e}")
async def gathersnap(action,page):
    try:

        snapshot = await page.locator(action.get("locator")).aria_snapshot()
        print(snapshot)
    except Exception as e:
        logger.error(f"Failed to Snapshot - Action: {action}"),
        logger.error(f"Exception: {e}")
        await attach_allure_failure_details(page, action=action, name="Snapshot Failure")
        await addFail(f"Unable to snapshot {action.get("locator")}")


async def downloadFile(action, element, page):
    try:
        async with page.expect_download() as download_info:
           await _root(page, action).locator(action.get("locator")).click()
        download = await download_info.value
        # The site picks suggested_filename: keep only the base name so it can't leave reports/downloads
        filename = os.path.basename(download.suggested_filename.replace("\\", "/")) or "download"
        if filename in (".", ".."):
            filename = "download"
        await download.save_as("./reports/downloads/" + filename)

    except Exception as e:
        logger.error(f"Failed to download - Action: {action}"),
        logger.error(f"Exception: {e}")
        await attach_allure_failure_details(page, action=action, name="Download Failure")
        await addFail(f"Unable to download file: {action.get("locator")}")


async def saveResponse(page, element, responseURL: str, key: str, dictionaryContext):
    async with page.expect_response(
            responseURL,
            timeout=10000
    ) as response_info:
        await element.click()

    response = await response_info.value
    response_body = await response.json()

    agenda_no = response_body.get(key)
    dictionaryContext.set(key, agenda_no)

