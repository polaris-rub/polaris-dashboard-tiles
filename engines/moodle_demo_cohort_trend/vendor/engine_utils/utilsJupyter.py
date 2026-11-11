import glob
import json
import math
import os
import re
import requests

PAGE_SIZE = 1000

# this module loads statements from a json file and saves results to a json file instead of accessing the stupla x api
# file_to_read = 'data/stupla_x_api_statements.json'
# file_to_read = 'data/buffer.json'


outfile_counter = 0


def get_statements_page(api_url, analytics_token, last_object_id=None, retries=10,
                        additional_filters: dict = None):
    statements = get_statements(api_url, analytics_token)
    if last_object_id is None:
        return statements

    last = str(last_object_id)
    return [s for s in statements if str(s.get('_id', '')) > last]

def get_statements(api_url, analytics_token, file_to_read='data/example_statements.json'):
    # reads data from local file instead of api

    statements = []
    data = []  # ensure it's always defined

    try:
        with open(file_to_read, encoding='utf-8') as json_file:
            data = json.load(json_file)
    except:
        try:
            data = read_broken_json(file_to_read)
        except:
            print("could not read file")

    for index, statement in enumerate(data):
        statement['_id'] = format(index+1, 'x').zfill(24)
    statements.extend(data)
    return statements


def read_broken_json(datafile):
    with open(datafile, 'r', encoding='utf-8') as file:
        content = file.read()

    content = '[' + content + ']'

    content = re.sub('}\n{', '},\n{', content)

    data = json.loads(content)
    return data


# Note that this
def get_existing_results(api_url, analytics_token, engine_name=None, context_id=None, page_size=None, retries=10,
                         engine_filters: dict = None):
    def matches_filters(document, filters):
        for field, expected in filters.items():
            if field == "page_size":
                continue
            parts = field.split(".")
            current = document
            for p in parts:
                if isinstance(current, dict) and p in current:
                    current = current[p]
                else:
                    return False
            # Support equality, membership, and simple $in
            if isinstance(expected, dict) and "$in" in expected:
                if current not in expected["$in"]:
                    return False
            elif isinstance(expected, (list, tuple)):
                if current not in expected:
                    return False
            elif current != expected:
                return False
        return True

    folder = f"results/{engine_name}"
    all_matches = []
    if context_id is not None:
        filepath = f"results/{engine_name}/result_{context_id}.json"
        if os.path.exists(filepath):
            with open(filepath, encoding='utf-8') as json_file:
                data = json.load(json_file)
                all_matches.append(data)


    else:
        for filepath in glob.glob(os.path.join(folder, "result_*.json")):
            try:
                with open(filepath, encoding='utf-8') as f:
                    data = json.load(f)
            except ValueError:
                try:
                    data = read_broken_json(open(filepath, encoding='utf-8'))
                except Exception:
                    continue

            if engine_filters is None or matches_filters(data, engine_filters):
                all_matches.append(data)

    total_results = len(all_matches)
    page_size = page_size or total_results
    total_pages = math.ceil(total_results / page_size) if page_size else 1
    page_results = all_matches[:page_size]

    return {
        "page": 1,
        "page_size": page_size,
        "total_pages": total_pages,
        "total_results": total_results,
        "results": {engine_name: page_results},
        "context_id": context_id,
    }


def save_results(api_url, analytics_token, results, retries=10):
    global outfile_counter
    # save results to file in data/results.json
    new_res = {}
    new_res.update(results)
    outfile_counter += 1
    context_id = new_res.get('context_id', "")
    time = new_res.get('time', 0)
    if time != 0:
        new_res.update({'time': 0})
    #     Storing the results under analytics_token as engine name is a dirty workaround until someone proposes a better
    # idea of mocking engine names
    with open(f'results/{analytics_token}/result_{context_id}.json', 'w', encoding='utf-8') as outfile:
        json.dump(new_res, outfile, indent=4, ensure_ascii=False)
