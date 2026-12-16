"""Локальный учебный REST-сервер; хранит контакты до остановки процесса."""
from flask import Flask, abort, jsonify, request

app = Flask(__name__)
app.json.ensure_ascii = False
contacts = {}


@app.get('/')
def index():
    return jsonify(status='CRM: локальный эмулятор', contacts=list(contacts.values()))


@app.post('/rest/1/test/<method>.json')
def api(method):
    data = request.get_json()
    if method == 'crm.duplicate.findbycomm':
        values = data.get('values', [])
        ids = [row['ID'] for key, row in contacts.items() if key in values]
        return jsonify(result={'CONTACT': ids} if ids else [])
    if method == 'crm.contact.add':
        row = data.get('fields', {})
        try:
            key = row['PHONE'][0]['VALUE']
        except (IndexError, KeyError, TypeError):
            abort(400)
        if key in contacts:
            abort(409)
        ident = len(contacts) + 1
        contacts[key] = {**row, 'ID': ident}
        return jsonify(result=ident)
    abort(404)


if __name__ == '__main__':
    app.json.compact = False
    app.run(host='127.0.0.1', port=18704, threaded=False)
