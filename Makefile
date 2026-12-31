.PHONY: demo-data validate-demo test

demo-data:
	python backend/scripts/generate_fake_data.py --seed 42
	python backend/scripts/load_fake_data.py

validate-demo:
	python backend/scripts/validate_inputs.py data/examples_FAKE/demo

test:
	python -m pytest backend/tests
