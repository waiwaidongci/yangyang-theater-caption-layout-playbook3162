.PHONY: test demo row-demo run
test:
	python3 -m unittest
demo:
	python3 -m service demo
row-demo:
	python3 -m service --db state/row.sqlite3 demo --scenario fixtures/row_scenario.json
run:
	python3 -m service serve
