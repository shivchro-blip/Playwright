from logging import exception, error
import yaml
from pathlib import Path
import json
from utils.dictionary import Dictionary
import utils.action_helper as ActionHelper
from utils.errors import addFail, addWarn, allure_step, attach_allure_failure_details
import asyncio
import logging
from utils.log_level import from_env as _log_level
import re
import json
import pytest
from playwright.async_api import  Page,expect, async_playwright, Playwright
from playwright.async_api import Error as PlaywrightError
import warnings
import os

logger = logging.getLogger(__name__)
logger.setLevel(_log_level())

logging.getLogger('playwright').setLevel(logging.INFO)
logging.getLogger('asyncio').setLevel(logging.INFO)

async def takeSnapshot(page):
    try:
        snapshot = await page.locator("body").aria_snapshot()
    except Exception as e:
        logger.info("Snapshot Error")
    return snapshot

async def convert_yaml_to_json(input_file_path):
    try:
        python_object = yaml.safe_load(input_file_path)


        json_output_str = json.dumps(python_object, indent=4)

        return json_output_str
    except yaml.YAMLError as e:
        logger.error(f"YAML parsing error: {e}")
        return None
    except Exception as e:
        logger.error(f"An unexpected conversion error occurred: {e}")
        return None


async def save_json_file(json_data, screen_name, base_directory='data'):
    """Write JSON text to <base_directory>/<screen_name>/<screen_name>.json, overwriting it. True if saved."""
    try:
        screen_folder = Path(base_directory) / screen_name
        json_file_path = screen_folder / f"{screen_name}.json"


        screen_folder.mkdir(parents=True, exist_ok=True)
        data = json.loads(json_data)
        with open(json_file_path, 'w', encoding='utf-8') as json_file:
            json.dump(data, json_file, indent=4)

        logger.info(f"Successfully saved JSON to '{json_file_path}'")
        return True

    except Exception as e:
        logger.error(f"An error occurred while saving the JSON file: {e}")
        return False


async def save_yaml_file(yaml_data, screen_name, base_directory='data'):
    """Write YAML text to <base_directory>/<screen_name>/<screen_name>.yaml, overwriting it. True if saved."""
    try:
        screen_folder = Path(base_directory) / screen_name
        yaml_file_path = screen_folder / f"{screen_name}.yaml"


        screen_folder.mkdir(parents=True, exist_ok=True)
        print(yaml_data)
        with open(yaml_file_path, 'w', encoding='utf-8') as yaml_file:
            yaml_file.write(yaml_data)

        logger.info(f"Successfully saved YAML to '{yaml_file_path}'")
        return True

    except Exception as e:
        logger.error(f"An error occurred while saving the YAML file: {e}")
        return False