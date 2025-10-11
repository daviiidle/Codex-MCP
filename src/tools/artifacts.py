"""Tools for downloading and parsing CI artifacts."""

import os
import zipfile
from pathlib import Path
from typing import List
from xml.etree import ElementTree as ET

import httpx

from ..utils.logger import get_logger


class ArtifactTools:
    """Tools for working with CI artifacts."""

    def __init__(self, repo_root: str | None = None):
        self.repo_root = Path(repo_root or os.getenv("DEFAULT_REPO_ROOT", ".")).resolve()
        self.logger = get_logger()

    async def download(self, url: str, extract_to: str = "artifacts") -> dict:
        """
        Download and optionally extract an artifact.

        Args:
            url: URL to download from
            extract_to: Directory to extract to (relative to repo root)

        Returns:
            {
                "success": bool,
                "path": str,
                "extracted": bool,
                "files": List[str],
                "error": str | None
            }
        """
        self.logger.log("artifact_download", "start", "started", {"url": url})

        extract_path = self.repo_root / extract_to
        extract_path.mkdir(parents=True, exist_ok=True)

        # Determine filename from URL
        filename = url.split("/")[-1] or "artifact.zip"
        file_path = extract_path / filename

        try:
            # Download file
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.get(url)
                response.raise_for_status()

                with open(file_path, "wb") as f:
                    f.write(response.content)

            # Try to extract if it's a zip
            extracted = False
            extracted_files = []

            if zipfile.is_zipfile(file_path):
                with zipfile.ZipFile(file_path, "r") as zip_ref:
                    zip_ref.extractall(extract_path)
                    extracted_files = zip_ref.namelist()
                    extracted = True

            self.logger.log(
                "artifact_download",
                "complete",
                "success",
                {"files_extracted": len(extracted_files)},
            )

            return {
                "success": True,
                "path": str(file_path),
                "extracted": extracted,
                "files": extracted_files,
                "error": None,
            }

        except httpx.HTTPError as e:
            error = f"HTTP error: {str(e)}"
            self.logger.log("artifact_download", "error", "error", error=error)
            return {
                "success": False,
                "path": "",
                "extracted": False,
                "files": [],
                "error": error,
            }

        except Exception as e:
            error = f"Download failed: {str(e)}"
            self.logger.log("artifact_download", "error", "error", error=error)
            return {
                "success": False,
                "path": "",
                "extracted": False,
                "files": [],
                "error": error,
            }

    def parse_junit(self, glob_pattern: str) -> dict:
        """
        Parse JUnit XML test reports.

        Args:
            glob_pattern: Glob pattern to find XML files (e.g., "artifacts/**/*.xml")

        Returns:
            {
                "success": bool,
                "reports": List[{
                    "file": str,
                    "tests": int,
                    "failures": int,
                    "errors": int,
                    "skipped": int,
                    "time": float,
                    "test_cases": List[{"name": str, "status": str, "message": str}]
                }],
                "summary": {"total_tests": int, "total_failures": int, ...},
                "error": str | None
            }
        """
        self.logger.log("artifact_parse_junit", "start", "started", {"pattern": glob_pattern})

        try:
            # Find matching XML files
            xml_files = list(self.repo_root.glob(glob_pattern))

            if not xml_files:
                return {
                    "success": False,
                    "reports": [],
                    "summary": {},
                    "error": f"No files found matching pattern: {glob_pattern}",
                }

            reports = []
            total_tests = 0
            total_failures = 0
            total_errors = 0
            total_skipped = 0

            for xml_file in xml_files:
                report = self._parse_junit_file(xml_file)
                if report:
                    reports.append(report)
                    total_tests += report["tests"]
                    total_failures += report["failures"]
                    total_errors += report["errors"]
                    total_skipped += report["skipped"]

            summary = {
                "total_tests": total_tests,
                "total_failures": total_failures,
                "total_errors": total_errors,
                "total_skipped": total_skipped,
                "total_passed": total_tests - total_failures - total_errors - total_skipped,
            }

            self.logger.log(
                "artifact_parse_junit", "complete", "success", {"reports_parsed": len(reports)}
            )

            return {
                "success": True,
                "reports": reports,
                "summary": summary,
                "error": None,
            }

        except Exception as e:
            error = f"Parsing failed: {str(e)}"
            self.logger.log("artifact_parse_junit", "error", "error", error=error)
            return {
                "success": False,
                "reports": [],
                "summary": {},
                "error": error,
            }

    def _parse_junit_file(self, xml_file: Path) -> dict | None:
        """Parse a single JUnit XML file."""
        try:
            tree = ET.parse(xml_file)
            root = tree.getroot()

            # JUnit XML can have testsuite or testsuites as root
            if root.tag == "testsuites":
                suites = root.findall("testsuite")
            else:
                suites = [root]

            tests = 0
            failures = 0
            errors = 0
            skipped = 0
            time_total = 0.0
            test_cases = []

            for suite in suites:
                tests += int(suite.get("tests", 0))
                failures += int(suite.get("failures", 0))
                errors += int(suite.get("errors", 0))
                skipped += int(suite.get("skipped", 0))
                time_total += float(suite.get("time", 0))

                # Parse individual test cases
                for testcase in suite.findall("testcase"):
                    name = f"{testcase.get('classname', '')}.{testcase.get('name', '')}"
                    status = "passed"
                    message = ""

                    if testcase.find("failure") is not None:
                        status = "failed"
                        failure_elem = testcase.find("failure")
                        message = failure_elem.get("message", "") or failure_elem.text or ""
                    elif testcase.find("error") is not None:
                        status = "error"
                        error_elem = testcase.find("error")
                        message = error_elem.get("message", "") or error_elem.text or ""
                    elif testcase.find("skipped") is not None:
                        status = "skipped"

                    test_cases.append({"name": name, "status": status, "message": message[:200]})

            return {
                "file": str(xml_file.relative_to(self.repo_root)),
                "tests": tests,
                "failures": failures,
                "errors": errors,
                "skipped": skipped,
                "time": time_total,
                "test_cases": test_cases,
            }

        except Exception as e:
            self.logger.log(
                "artifact_parse_junit",
                "file_error",
                "error",
                {"file": str(xml_file), "error": str(e)},
            )
            return None
