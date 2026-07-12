"""
app/repositories/appwrite.py
────────────────────────────
Data access layer for Appwrite database collection rows.
Primes in-memory caches to reduce API query roundtrip latency.
"""

import json
import logging
from typing import Dict, List, Any, Optional
from appwrite.client import Client
from appwrite.services.tables_db import TablesDB
from appwrite.query import Query
from app.core.config import get_settings

logger = logging.getLogger("api_gateway")


class AppwriteRepository:
    """
    Handles connections to Appwrite DB and maintains the in-memory cache
    of crops metadata, stage durations, and pathology details.
    """
    def __init__(self):
        settings = get_settings()
        self.settings = settings

        # 1. Initialize SDK Client
        self.client = Client()
        self.client.set_endpoint(settings.appwrite_endpoint)
        self.client.set_project(settings.appwrite_project_id)
        self.client.set_key(settings.appwrite_api_key)

        # 2. Expose the tables database service
        self.db = TablesDB(self.client)
        self.database_id = settings.appwrite_database_id

        # 3. Internal Caches
        self._crops_cache: List[Dict[str, Any]] = []
        self._plans_cache: Dict[int, Dict[str, Any]] = {}
        self._disease_profiles_cache: Dict[str, Dict[str, Any]] = {}

    def load_crops_cache(self) -> None:
        """
        Loads the ecocrop and creative metadata descriptions from Appwrite.
        """
        plant_table = self.settings.appwrite_plant_collection_id
        ecocrop_table = self.settings.appwrite_ecocrop_collection_id

        logger.info("Priming plant advice crops cache from Appwrite...")

        # 1. Retrieve creative details (description, photo URLs)
        metadata_map: Dict[str, Dict[str, Any]] = {}
        limit, offset = 100, 0
        while True:
            try:
                response = self.db.list_rows(
                    database_id=self.database_id,
                    table_id=plant_table,
                    queries=[Query.limit(limit), Query.offset(offset)],
                )
                rows = getattr(response, "rows", [])
                for row in rows:
                    row_data = getattr(row, "data", {})
                    eid = str(getattr(row, "$id", getattr(row, "id", None)))
                    metadata_map[eid] = {
                        "plant_name": row_data.get("plant_name"),
                        "description": row_data.get("description"),
                        "img_url": row_data.get("img_url"),
                    }
                if len(rows) < limit:
                    break
                offset += limit
            except Exception as e:
                logger.error(f"Failed to fetch plant descriptions: {e}")
                break

        # 2. Retrieve ecocrops biological requirement attributes
        crops: List[Dict[str, Any]] = []
        offset = 0
        while True:
            try:
                response = self.db.list_rows(
                    database_id=self.database_id,
                    table_id=ecocrop_table,
                    queries=[Query.limit(limit), Query.offset(offset)],
                )
                rows = getattr(response, "rows", [])
                for row in rows:
                    row_data = getattr(row, "data", {})
                    info_raw = row_data.get("info", "{}")
                    crop = json.loads(info_raw) if isinstance(info_raw, str) else info_raw
                    eid = str(getattr(row, "$id", getattr(row, "id", None)))
                    crop["ecocrop_id"] = eid
                    if eid in metadata_map:
                        crop["creative_plant_name"] = metadata_map[eid]["plant_name"]
                        crop["creative_description"] = metadata_map[eid]["description"]
                        crop["creative_img_url"] = metadata_map[eid]["img_url"]
                    crops.append(crop)
                if len(rows) < limit:
                    break
                offset += limit
            except Exception as e:
                logger.error(f"Failed to fetch biological requirements: {e}")
                break

        self._crops_cache = crops
        logger.info(f"Crops cache loaded successfully ({len(self._crops_cache)} entries).")

    def load_plans_cache(self) -> None:
        """
        Loads baseline stage durations and binds them with ecocrops.
        """
        baseline_table = self.settings.appwrite_baseline_collection_id
        ecocrop_table = self.settings.appwrite_ecocrop_collection_id

        logger.info("Priming plant planner cache from Appwrite...")
        cache: Dict[int, Dict[str, Any]] = {}

        # 1. Fetch stage baseline duration arrays
        limit, offset = 100, 0
        while True:
            try:
                response = self.db.list_rows(
                    database_id=self.database_id,
                    table_id=baseline_table,
                    queries=[Query.limit(limit), Query.offset(offset)],
                )
                rows = getattr(response, "rows", [])
                for row in rows:
                    row_data = getattr(row, "data", {})
                    rid = getattr(row, "$id", getattr(row, "id", None))
                    info_raw = row_data.get("info", "{}")
                    crop_stages = json.loads(info_raw) if isinstance(info_raw, str) else info_raw
                    if rid:
                        try:
                            cache[int(rid)] = crop_stages
                        except ValueError:
                            logger.warning(f"Ignored non-numeric index row ID: {rid}")
                if len(rows) < limit:
                    break
                offset += limit
            except Exception as e:
                logger.error(f"Failed to fetch stage durations: {e}")
                break

        # 2. Bind ecocrops constraints for planners
        offset = 0
        while True:
            try:
                response = self.db.list_rows(
                    database_id=self.database_id,
                    table_id=ecocrop_table,
                    queries=[Query.limit(limit), Query.offset(offset)],
                )
                rows = getattr(response, "rows", [])
                for row in rows:
                    row_data = getattr(row, "data", {})
                    rid = getattr(row, "$id", getattr(row, "id", None))
                    info_raw = row_data.get("info", "{}")
                    crop_req = json.loads(info_raw) if isinstance(info_raw, str) else info_raw
                    if rid:
                        try:
                            crop_id = int(rid)
                            if crop_id in cache:
                                cache[crop_id]["requirements"] = crop_req.get("temperature_requirements_c", {})
                                cache[crop_id]["growing_season_months"] = crop_req.get("growing_season_months", [])
                        except ValueError:
                            logger.warning(f"Ignored non-numeric index row ID in ecocrops: {rid}")
                if len(rows) < limit:
                    break
                offset += limit
            except Exception as e:
                logger.error(f"Failed to fetch ecocrops: {e}")
                break

        self._plans_cache = cache
        logger.info(f"Planner cache loaded successfully ({len(self._plans_cache)} entries).")

    def load_disease_profiles_cache(self) -> None:
        """
        Loads disease treatment/symptoms guides from pathology collection.
        """
        pathology_table = self.settings.appwrite_pathology_collection_id

        logger.info("Priming plant pathology profiles cache from Appwrite...")
        cache: Dict[str, Dict[str, Any]] = {}
        limit, offset = 100, 0
        while True:
            try:
                response = self.db.list_rows(
                    database_id=self.database_id,
                    table_id=pathology_table,
                    queries=[Query.limit(limit), Query.offset(offset)],
                )
                rows = getattr(response, "rows", [])
                for row in rows:
                    row_data = getattr(row, "data", {})
                    class_key = getattr(row, "$id", getattr(row, "id", None))
                    if class_key:
                        cache[class_key] = row_data
                if len(rows) < limit:
                    break
                offset += limit
            except Exception as e:
                logger.error(f"Failed to fetch disease profiles: {e}")
                break

        self._disease_profiles_cache = cache
        logger.info(f"Pathology cache loaded successfully ({len(self._disease_profiles_cache)} entries).")

    def get_crops(self) -> List[Dict[str, Any]]:
        return self._crops_cache

    def get_plan_crop(self, crop_id: int) -> Optional[Dict[str, Any]]:
        return self._plans_cache.get(crop_id)

    def get_disease_profile(self, disease_class: str) -> Optional[Dict[str, Any]]:
        return self._disease_profiles_cache.get(disease_class)


# Singleton instances
appwrite_repo = AppwriteRepository()
