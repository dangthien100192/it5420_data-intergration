.PHONY: install install-ml browsers infra init crawl-all smoke api test quality normalize candidates label-export score canonical pipeline status

install:
	python -m pip install -r requirements.txt
	python -m pip install -e .

install-ml:
	python -m pip install -r requirements-ml.txt

browsers:
	playwright install chromium

infra:
	docker compose up -d mongodb elasticsearch kibana

init:
	python scripts/init_mongo.py
	python scripts/create_es_index.py

crawl-all:
	scrapy crawl viettelstore
	scrapy crawl fptshop
	scrapy crawl thegioididong
	scrapy crawl cellphones

smoke:
	python scripts/smoke_test_all.py

quality:
	python scripts/validate_pilot_data.py

normalize:
	python scripts/normalize_products.py

candidates:
	python scripts/generate_matching_pairs.py

label-export:
	python scripts/export_labeling_pairs.py

score:
	python scripts/score_matching_pairs.py

canonical:
	python scripts/build_canonical_records.py

pipeline:
	python scripts/run_integration_pipeline.py

status:
	python scripts/pipeline_status.py

api:
	uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

test:
	python -m pytest -q
