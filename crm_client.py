"""Синхронизация владельцев проектов ЛР5 с контактами Битрикс24."""
import json
import logging
import re
import sqlite3
import sys
from pathlib import Path
from time import perf_counter

import requests


def fields(name, phone):
    # Порядок в источнике: фамилия, имя, необязательное отчество.
    parts = name.split()
    word = r"[А-Яа-яЁё]+(?:-[А-Яа-яЁё]+)*"
    if len(parts) not in (2, 3) or not all(re.fullmatch(word, p) for p in parts):
        raise ValueError('Неверное ФИО')
    digits = re.sub(r'[ ()-]', '', phone)
    if not re.fullmatch(r'(?:\+7|8|7)[0-9]{10}', digits):
        raise ValueError('Неверный телефон РФ')
    last, first, *middle = [p.title() for p in parts]
    return {'LAST_NAME': last, 'NAME': first, 'SECOND_NAME': ' '.join(middle),
            'PHONE': [{'VALUE': '+7' + digits[-10:], 'VALUE_TYPE': 'WORK'}]}


def call(url, method, payload):
    try:
        r = requests.post(f'{url.rstrip("/")}/{method}.json', json=payload, timeout=5)
        logging.info('%s HTTP %s', method, r.status_code)
        r.raise_for_status()
        body = r.json()
        if 'result' not in body:
            raise ValueError('Ответ CRM без result')
        return body['result']
    except (requests.RequestException, ValueError) as exc:
        # URL вебхука и персональные данные не попадают в журнал.
        logging.error('%s failed: %s', method, type(exc).__name__)
        raise RuntimeError(f'Сбой CRM: {method}') from None


def sync(url, name, phone):
    contact = fields(name, phone)
    found = call(url, 'crm.duplicate.findbycomm', {
        'entity_type': 'CONTACT', 'type': 'PHONE',
        'values': [contact['PHONE'][0]['VALUE']]})
    if not isinstance(found, dict) and found != []:
        raise RuntimeError('Неожиданный ответ поиска')
    if found and found.get('CONTACT'):
        return 'Пропущен дубль', found['CONTACT'][0]
    return 'Создан контакт', call(url, 'crm.contact.add', {'fields': contact})


def main():
    cfg = json.loads(Path('config.json').read_text(encoding='utf-8-sig'))
    phones = json.loads(Path(cfg['phones']).read_text(encoding='utf-8-sig'))
    # mode=ro защищает существующий снимок ЛР5 от изменений.
    uri = Path(cfg['source']).resolve().as_uri() + '?mode=ro'
    started = perf_counter()
    failed = 0
    with sqlite3.connect(uri, uri=True) as db:
        for uid, name in db.execute('SELECT id, name FROM users ORDER BY id'):
            try:
                state, ident = sync(cfg['url'], name, phones[uid])
                print(f'{state}: ID={ident}')
                logging.info('%s ID=%s', state, ident)
            except (KeyError, ValueError, RuntimeError) as exc:
                failed += 1
                print('Запись отклонена:', exc)
                logging.warning('Запись отклонена: %s', type(exc).__name__)
    print(f'Время пакета: {perf_counter() - started:.6f} с; ошибок: {failed}')
    return int(bool(failed))


if __name__ == '__main__':
    logging.basicConfig(filename='crm_sync.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s', encoding='utf-8')
    sys.exit(main())
