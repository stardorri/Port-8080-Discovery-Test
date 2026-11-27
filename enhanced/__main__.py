import argparse
import json
from .database import Database
from .scanner import scan

def main():
    p=argparse.ArgumentParser(description='Local lab monitoring and history')
    p.add_argument('--db',default='lab.sqlite3')
    sub=p.add_subparsers(dest='command',required=True)
    s=sub.add_parser('scan'); s.add_argument('host'); s.add_argument('start',type=int); s.add_argument('end',type=int)
    h=sub.add_parser('history'); h.add_argument('host'); h.add_argument('--minimum',type=int,default=0)
    n=sub.add_parser('note'); n.add_argument('session',type=int); n.add_argument('text')
    r=sub.add_parser('purge'); r.add_argument('days',type=int)
    a=p.parse_args(); db=Database(a.db)
    try:
        if a.command=='scan':
            rows=scan(a.host,a.start,a.end); result={'session':db.save(a.host,rows),'observations':rows}
        elif a.command=='history': result=db.history(a.host,a.minimum)
        elif a.command=='note': db.note(a.session,a.text); result={'saved':True}
        else: result={'deleted_sessions':db.purge(a.days)}
        print(json.dumps(result,indent=2))
    finally: db.close()
if __name__=='__main__': main()
