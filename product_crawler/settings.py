import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BOT_NAME = "product_crawler"
SPIDER_MODULES = ["product_crawler.spiders"]
NEWSPIDER_MODULE = "product_crawler.spiders"

USER_AGENT = os.getenv(
    "CRAWLER_USER_AGENT",
    "ProductResearchCrawler/1.0 (+mailto:your-email@example.com)",
)
ROBOTSTXT_OBEY = os.getenv("ROBOTSTXT_OBEY", "1") == "1"

CONCURRENT_REQUESTS = int(os.getenv("CONCURRENT_REQUESTS", "8"))
CONCURRENT_REQUESTS_PER_DOMAIN = int(
    os.getenv("CONCURRENT_REQUESTS_PER_DOMAIN", "2")
)
DOWNLOAD_DELAY = float(os.getenv("DOWNLOAD_DELAY", "1.5"))
DOWNLOAD_TIMEOUT = 45
COOKIES_ENABLED = True
TELNETCONSOLE_ENABLED = False

RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [408, 425, 429, 500, 502, 503, 504, 522, 524]

AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1.5
AUTOTHROTTLE_MAX_DELAY = 30.0
AUTOTHROTTLE_TARGET_CONCURRENCY = 1.0
AUTOTHROTTLE_DEBUG = False

FEED_EXPORT_ENCODING = "utf-8"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

ITEM_PIPELINES = {
    "product_crawler.pipelines.CleanProductPipeline": 100,
    "product_crawler.pipelines.ValidateProductPipeline": 200,
    "product_crawler.pipelines.HtmlSnapshotPipeline": 250,
    "product_crawler.pipelines.IntegrationMappingPipeline": 275,
    "product_crawler.pipelines.MongoPipeline": 300,
    "product_crawler.pipelines.ElasticsearchPipeline": 400,
}

ENABLE_PLAYWRIGHT = os.getenv("ENABLE_PLAYWRIGHT", "0") == "1"
if ENABLE_PLAYWRIGHT:
    TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
    DOWNLOAD_HANDLERS = {
        "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
    }
    PLAYWRIGHT_BROWSER_TYPE = "chromium"
    PLAYWRIGHT_MAX_CONTEXTS = 1
    PLAYWRIGHT_MAX_PAGES_PER_CONTEXT = 2
    PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 45_000
    PLAYWRIGHT_ABORT_REQUEST = "product_crawler.middlewares.abort_playwright_request"

SAVE_HTML_SNAPSHOTS = os.getenv("SAVE_HTML_SNAPSHOTS", "0") == "1"
SNAPSHOT_DIR = str(Path(os.getenv("SNAPSHOT_DIR", "./data/snapshots")))

ENABLE_MONGO = os.getenv("ENABLE_MONGO", "1") == "1"
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "product_integration")
MONGO_FAIL_ON_ERROR = os.getenv("MONGO_FAIL_ON_ERROR", "1") == "1"
MONGO_CONNECT_TIMEOUT_MS = int(os.getenv("MONGO_CONNECT_TIMEOUT_MS", "5000"))
MONGO_SERVER_SELECTION_TIMEOUT_MS = int(
    os.getenv("MONGO_SERVER_SELECTION_TIMEOUT_MS", "5000")
)

ENABLE_ELASTIC = os.getenv("ENABLE_ELASTIC", "1") == "1"
ELASTICSEARCH_URL = os.getenv("ELASTICSEARCH_URL", "http://localhost:9200")
ELASTICSEARCH_INDEX = os.getenv("ELASTICSEARCH_INDEX", "raw-products-v2")
ELASTIC_FAIL_ON_ERROR = os.getenv("ELASTIC_FAIL_ON_ERROR", "0") == "1"

VIETTEL_USE_PLAYWRIGHT = os.getenv("VIETTEL_USE_PLAYWRIGHT", "0") == "1"
VIETTEL_MAX_LOAD_MORE = int(os.getenv("VIETTEL_MAX_LOAD_MORE", "25"))

ENABLE_INTEGRATION_MAPPING = os.getenv("ENABLE_INTEGRATION_MAPPING", "1") == "1"
MAPPING_DIR = os.getenv("MAPPING_DIR", "config/mappings")
