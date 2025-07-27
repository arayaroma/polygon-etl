test:
	pytest

cov:
	pytest --cov=polygon_etl --cov-report=xml:coverage.xml 

install:
	pip install -e .