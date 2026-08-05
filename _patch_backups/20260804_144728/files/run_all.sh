#!/usr/bin/env bash
set -euo pipefail
scrapy crawl viettelstore
scrapy crawl fptshop
scrapy crawl thegioididong
scrapy crawl cellphones
