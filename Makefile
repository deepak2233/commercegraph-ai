.PHONY: install data run test
install:
	python -m pip install -r requirements.txt
data:
	python -m pipelines.retail
run:
	uvicorn commercegraph.api:app --host 127.0.0.1 --port 8000
test:
	python -m unittest discover -s tests -v
