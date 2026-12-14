"""Local café workflow. Actual staff confirmations are distinct from ETA simulation."""
import csv
import json
import math
import time
import html
from dataclasses import dataclass
from datetime import datetime,timedelta,timezone
from pathlib import Path

from .storage import integer

STATUS = {'waiting':'Chờ pha', 'brewing':'Đang pha', 'ready':'Sẵn sàng giao',
          'served':'Đã giao', 'cancelled':'Đã hủy'}
POLICIES = ('FCFS', 'SJF', 'Priority + Aging')
CHANNELS = ('Tại bàn', 'Mang đi')
LOCAL_TZ=timezone(timedelta(hours=7))


def short_text(value, label, limit=160, required=False):
    value = str(value).strip()
    if len(value)>limit or (required and not value):
        raise ValueError(f'{label}: cần {1 if required else 0}–{limit} ký tự.')
    return value


@dataclass(frozen=True)
class Dispatch:
    station: int
    line_ids: tuple
    duration: int
    start: float
    finish: float
    active: bool = False


def dispatch_key(line, now, config):
    fifo = (line['created_at'], line['id'])
    if config['algorithm']=='SJF':return (line['unit_seconds']*line['quantity'],)+fifo
    if config['algorithm']=='Priority + Aging':
        return (max(1,line['priority']-int(max(0,now-line['created_at'])//config['aging'])),)+fifo
    return fifo


def choose_group(lines, now, config):
    if not lines:return []
    first=min(lines,key=lambda row:dispatch_key(row,now,config))
    group=[first]
    if config['batching']:
        signature=lambda row:(row['drink_id'],row['unit_seconds'],row['prep_note'].casefold(),row['ticket_note'].casefold())
        eligible=[r for r in lines if r['id']!=first['id'] and signature(r)==signature(first)]
        eligible.sort(key=lambda row:dispatch_key(row,now,config))
        # Limits apply to order lines and total cups, including cups in the primary line.
        cups=first['quantity']
        for row in eligible:
            if len(group)>=config['max_lines']:break
            if cups+row['quantity']<=config['max_cups']:
                group.append(row);cups+=row['quantity']
    return group


def group_duration(group, config):
    cups=sum(row['quantity'] for row in group)
    if config['batching'] and cups>1:
        return math.ceil(group[0]['unit_seconds']*(1+(cups-1)*config['factor']))
    return sum(row['unit_seconds']*row['quantity'] for row in group)


class Operations:
    def __init__(self, store, clock=None):
        self.store=store;self.db=store.db;self.clock=clock or time.time
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS live_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, customer TEXT NOT NULL,
            channel TEXT NOT NULL, note TEXT NOT NULL, priority INTEGER NOT NULL,
            created_at REAL NOT NULL, target_minutes INTEGER NOT NULL,
            cancelled_at REAL, cancel_reason TEXT, served_at REAL);
        CREATE TABLE IF NOT EXISTS live_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, station INTEGER NOT NULL,
            started_at REAL NOT NULL, expected_finish REAL NOT NULL,
            finished_at REAL, algorithm TEXT NOT NULL, factor REAL NOT NULL,
            expected_duration INTEGER NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS one_live_job_per_station
            ON live_jobs(station) WHERE finished_at IS NULL;
        CREATE TABLE IF NOT EXISTS live_lines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES live_tickets(id),
            drink_id INTEGER NOT NULL, drink_name TEXT NOT NULL,
            unit_seconds INTEGER NOT NULL, quantity INTEGER NOT NULL,
            unit_price INTEGER NOT NULL, prep_note TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'waiting',
            job_id INTEGER REFERENCES live_jobs(id), started_at REAL, finished_at REAL);
        CREATE TABLE IF NOT EXISTS live_unavailable (drink_id INTEGER PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS live_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL,
            action TEXT NOT NULL, ticket_id INTEGER, detail TEXT NOT NULL);
        ''')
        self.revision=0

    def config(self):
        row=self.db.execute("SELECT value FROM settings WHERE key='live_config'").fetchone()
        return json.loads(row[0]) if row else dict(algorithm='Priority + Aging',aging=120,
            batching=True,factor=.75,max_lines=4,max_cups=8,stations=1)

    def save_config(self, algorithm, aging, batching, factor, max_lines, max_cups, stations):
        if algorithm not in POLICIES:raise ValueError('Chọn thuật toán hợp lệ.')
        try:factor=float(str(factor).replace(',','.'))
        except ValueError:raise ValueError('Hệ số gộp cần là số lớn hơn 0 và không quá 1.') from None
        if not math.isfinite(factor) or not 0<factor<=1:raise ValueError('Hệ số gộp cần lớn hơn 0 và không quá 1.')
        config=dict(algorithm=algorithm,aging=integer(aging,'Aging',1,86400),batching=bool(batching),
            factor=factor,max_lines=integer(max_lines,'Số dòng/mẻ',1,20),
            max_cups=integer(max_cups,'Số ly/mẻ',1,100),stations=integer(stations,'Số quầy',1,4))
        active=self.active_jobs()
        if any(job['station']>config['stations'] for job in active):
            raise ValueError('Quầy đang pha không thể bị tắt. Hoàn thành lượt pha trước khi giảm số quầy.')
        if any(line['quantity']>config['max_cups'] for line in self.lines(waiting=True)):
            raise ValueError('Có dòng đang chờ vượt số ly/mẻ mới. Sửa/tách dòng đó trước khi giảm giới hạn.')
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES('live_config',?)",(json.dumps(config),))
            self._event('Cấu hình',None,json.dumps(config,ensure_ascii=False))
        self.revision+=1

    def _rows(self, sql, args=()):
        cursor=self.db.execute(sql,args);names=[c[0] for c in cursor.description]
        return [dict(zip(names,row)) for row in cursor]

    def _event(self, action, ticket_id, detail):
        self.db.execute('INSERT INTO live_events(at,action,ticket_id,detail) VALUES(?,?,?,?)',
            (self.clock(),action,ticket_id,detail))

    def unavailable(self):
        return {row[0] for row in self.db.execute('SELECT drink_id FROM live_unavailable')}

    def set_available(self, drink_id, available):
        if not any(d.id==drink_id for d in self.store.drinks()):raise ValueError('Món không còn trong menu.')
        with self.db:
            if available:self.db.execute('DELETE FROM live_unavailable WHERE drink_id=?',(drink_id,))
            else:self.db.execute('INSERT OR IGNORE INTO live_unavailable VALUES(?)',(drink_id,))
            self._event('Đang bán' if available else 'Tạm hết món',None,f'Món #{drink_id}')
        self.revision+=1

    def _validate_lines(self, lines):
        if not lines or len(lines)>40:raise ValueError('Mỗi hóa đơn cần 1–40 dòng đồ uống.')
        drinks={d.id:d for d in self.store.drinks()};unavailable=self.unavailable();parsed=[]
        for item in lines:
            did=integer(item['drink_id'],'Mã đồ uống',1,2147483647)
            if did not in drinks or did in unavailable:raise ValueError('Món đã bị xóa hoặc đang tạm hết. Chọn món khác.')
            drink=drinks[did];qty=integer(item['quantity'],'Số ly mỗi dòng (tách dòng nếu nhiều hơn)',1,self.config()['max_cups'])
            parsed.append((drink.id,drink.name,drink.seconds,qty,drink.price,
                short_text(item.get('prep_note',''),'Ghi chú món',160)))
        return parsed

    def save_ticket(self, customer, channel, note, priority, target_minutes, lines, ticket_id=None):
        customer=short_text(customer,'Tên khách / bàn',80,True)
        if channel not in CHANNELS:raise ValueError('Chọn Tại bàn hoặc Mang đi.')
        note=short_text(note,'Ghi chú hóa đơn',160)
        priority=integer(priority,'Ưu tiên',1,10);target=integer(target_minutes,'Mục tiêu giao (phút)',1,240)
        parsed=self._validate_lines(lines)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if ticket_id is None:
                ticket_id=self.db.execute('INSERT INTO live_tickets(customer,channel,note,priority,created_at,target_minutes) VALUES(?,?,?,?,?,?)',
                    (customer,channel,note,priority,self.clock(),target)).lastrowid
                action='Nhận đơn'
            else:
                ticket=self.ticket(ticket_id)
                if not ticket or ticket['status']!='waiting':raise ValueError('Chỉ sửa được hóa đơn chưa bắt đầu pha.')
                self.db.execute('UPDATE live_tickets SET customer=?,channel=?,note=?,priority=?,target_minutes=? WHERE id=?',
                    (customer,channel,note,priority,target,ticket_id))
                self.db.execute('DELETE FROM live_lines WHERE ticket_id=?',(ticket_id,))
                action='Sửa đơn chờ'
            self.db.executemany('INSERT INTO live_lines(ticket_id,drink_id,drink_name,unit_seconds,quantity,unit_price,prep_note) VALUES(?,?,?,?,?,?,?)',
                [(ticket_id,)+row for row in parsed])
            self._event(action,ticket_id,f'{customer} · {sum(r[3] for r in parsed)} ly')
        self.revision+=1
        return ticket_id

    def lines(self, ticket_id=None, waiting=False):
        sql='''SELECT l.*,t.customer,t.channel,t.note AS ticket_note,t.priority,
                 t.created_at,t.target_minutes FROM live_lines l
                 JOIN live_tickets t ON l.ticket_id=t.id'''
        clauses=[];args=[]
        if ticket_id is not None:clauses.append('l.ticket_id=?');args.append(ticket_id)
        if waiting:clauses.append("l.status='waiting' AND t.cancelled_at IS NULL AND t.served_at IS NULL")
        if clauses:sql+=' WHERE '+' AND '.join(clauses)
        return self._rows(sql+' ORDER BY l.id',args)

    def tickets(self):
        items=self._rows('SELECT * FROM live_tickets ORDER BY id DESC')
        grouped={}
        for line in self.lines():grouped.setdefault(line['ticket_id'],[]).append(line)
        for ticket in items:
            lines=grouped.get(ticket['id'],[]);states={line['status'] for line in lines}
            if ticket['cancelled_at'] is not None:state='cancelled'
            elif ticket['served_at'] is not None:state='served'
            elif states and states<={'ready'}:state='ready'
            elif states=={'waiting'}:state='waiting'
            else:state='brewing'
            ticket.update(status=state,lines=lines,total=sum(l['quantity']*l['unit_price'] for l in lines),
                cups=sum(l['quantity'] for l in lines),ready_cups=sum(l['quantity'] for l in lines if l['status']=='ready'))
        return items

    def ticket(self, ticket_id):
        return next((t for t in self.tickets() if t['id']==int(ticket_id)),None)

    def cancel_ticket(self, ticket_id, reason):
        reason=short_text(reason,'Lý do hủy',160,True)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            ticket=self.ticket(ticket_id)
            if not ticket or ticket['status']!='waiting':raise ValueError('Chỉ hủy cả hóa đơn khi mọi món còn chờ pha.')
            self.db.execute('UPDATE live_tickets SET cancelled_at=?,cancel_reason=? WHERE id=?',(self.clock(),reason,ticket_id))
            self.db.execute("UPDATE live_lines SET status='cancelled' WHERE ticket_id=?",(ticket_id,))
            self._event('Hủy đơn',ticket_id,reason)
        self.revision+=1

    def active_jobs(self):
        return self._rows('SELECT * FROM live_jobs WHERE finished_at IS NULL ORDER BY station')

    def recommend(self, station, now=None):
        station=integer(station,'Quầy',1,self.config()['stations'])
        if any(j['station']==station for j in self.active_jobs()):raise ValueError(f'Quầy {station} đang pha. Hoàn thành lượt hiện tại trước.')
        now=self.clock() if now is None else now;config=self.config()
        group=choose_group(self.lines(waiting=True),now,config)
        if not group:return None
        duration=group_duration(group,config)
        return Dispatch(station,tuple(r['id'] for r in group),duration,now,now+duration)

    def start_next(self, station):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            dispatch=self.recommend(station)
            if dispatch is None:raise ValueError('Chưa có món nào đang chờ.')
            config=self.config()
            jid=self.db.execute('INSERT INTO live_jobs(station,started_at,expected_finish,algorithm,factor,expected_duration) VALUES(?,?,?,?,?,?)',
                (dispatch.station,dispatch.start,dispatch.finish,config['algorithm'],config['factor'] if config['batching'] else 1.,dispatch.duration)).lastrowid
            for lid in dispatch.line_ids:
                cur=self.db.execute("UPDATE live_lines SET status='brewing',job_id=?,started_at=? WHERE id=? AND status='waiting'",(jid,dispatch.start,lid))
                if cur.rowcount!=1:raise ValueError('Hàng đợi vừa thay đổi. Hãy xem đề xuất mới.')
            for tid in {r['ticket_id'] for r in self.lines() if r['id'] in dispatch.line_ids}:
                self._event('Bắt đầu pha',tid,f'Quầy {station} · mẻ {jid} · dự kiến {dispatch.duration}s')
        self.revision+=1
        return jid

    def finish_job(self, job_id):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            jobs=[j for j in self.active_jobs() if j['id']==job_id]
            if not jobs:raise ValueError('Lượt pha không còn hoạt động hoặc đã hoàn thành.')
            now=self.clock();job=jobs[0]
            if now<job['started_at']:raise ValueError('Đồng hồ máy đã lùi. Kiểm tra thời gian hệ thống.')
            self.db.execute('UPDATE live_jobs SET finished_at=? WHERE id=?',(now,job_id))
            self.db.execute("UPDATE live_lines SET status='ready',finished_at=? WHERE job_id=?",(now,job_id))
            tids={r[0] for r in self.db.execute('SELECT DISTINCT ticket_id FROM live_lines WHERE job_id=?',(job_id,))}
            for tid in tids:self._event('Hoàn thành pha',tid,f'Quầy {job["station"]} · mẻ {job_id} · thực tế {now-job["started_at"]:.1f}s')
        self.revision+=1

    def serve_ticket(self, ticket_id):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            ticket=self.ticket(ticket_id)
            if not ticket or ticket['status']!='ready':raise ValueError('Chỉ giao khi tất cả món của hóa đơn đã pha xong.')
            self.db.execute('UPDATE live_tickets SET served_at=? WHERE id=?',(self.clock(),ticket_id))
            self._event('Đã giao khách',ticket_id,ticket['customer'])
        self.revision+=1

    def plan(self, now=None):
        """Project the pending queue, keeping actual active jobs fixed on each station."""
        now=self.clock() if now is None else now;config=self.config();available={s:now for s in range(1,config['stations']+1)}
        plan=[]
        for job in self.active_jobs():
            finish=max(now+1,job['expected_finish']);available[job['station']]=finish
            ids=tuple(r[0] for r in self.db.execute('SELECT id FROM live_lines WHERE job_id=?',(job['id'],)))
            plan.append(Dispatch(job['station'],ids,job['expected_duration'],job['started_at'],finish,True))
        remaining=self.lines(waiting=True)
        while remaining:
            station=min(available,key=lambda s:(available[s],s));start=available[station]
            group=choose_group(remaining,start,config);duration=group_duration(group,config)
            ids={r['id'] for r in group}
            plan.append(Dispatch(station,tuple(r['id'] for r in group),duration,start,start+duration))
            available[station]=start+duration;remaining=[r for r in remaining if r['id'] not in ids]
        return plan

    def estimates(self, now=None):
        now=self.clock() if now is None else now
        projected={lid:part.finish for part in self.plan(now) for lid in part.line_ids}
        values={}
        for t in self.tickets():
            if t['status'] in ('cancelled','served'):continue
            values[t['id']]=max([projected.get(l['id'],l['finished_at'] or now) for l in t['lines']]+[now])
        return values

    def events(self, limit=200):
        return self._rows('SELECT * FROM live_events ORDER BY id DESC LIMIT ?',(limit,))

    def summary(self, now=None):
        now=self.clock() if now is None else now;today=datetime.fromtimestamp(now,LOCAL_TZ).date()
        tickets=[t for t in self.tickets() if datetime.fromtimestamp(t['created_at'],LOCAL_TZ).date()==today]
        served=[t for t in tickets if t['status']=='served']
        return dict(tickets=len(tickets),waiting=sum(t['status']=='waiting' for t in tickets),
            brewing=sum(t['status']=='brewing' for t in tickets),ready=sum(t['status']=='ready' for t in tickets),
            served=len(served),cancelled=sum(t['status']=='cancelled' for t in tickets),
            served_value=sum(t['total'] for t in served),
            average_delivery=sum(t['served_at']-t['created_at'] for t in served)/len(served) if served else 0)

    def export(self, folder):
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
        tickets=self.tickets();lines=self.lines();jobs=self._rows('SELECT * FROM live_jobs ORDER BY id')
        payload={'exported_at':self.clock(),'config':self.config(),'tickets':tickets,'lines':lines,'jobs':jobs,'events':self._rows('SELECT * FROM live_events ORDER BY id')}
        (folder/'nhat_ky_van_hanh.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        with (folder/'hoa_don.csv').open('w',encoding='utf-8-sig',newline='') as f:
            keys=['id','customer','channel','status','created_at','served_at','cups','total','priority','target_minutes','note','cancel_reason']
            writer=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');writer.writeheader()
            writer.writerows({k:csv_safe(v) for k,v in t.items() if k in keys} for t in tickets)
        with (folder/'chi_tiet_mon.csv').open('w',encoding='utf-8-sig',newline='') as f:
            keys=['id','ticket_id','drink_name','quantity','unit_price','prep_note','status','created_at','started_at','finished_at','job_id']
            writer=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');writer.writeheader()
            writer.writerows({k:csv_safe(v) for k,v in line.items() if k in keys} for line in lines)
        return folder

    def receipt_html(self, ticket_id):
        ticket=self.ticket(ticket_id)
        if not ticket:raise ValueError('Không tìm thấy hóa đơn.')
        e=lambda value:html.escape(str(value))
        rows=''.join(f'<tr><td>{e(l["drink_name"])}<br><small>{e(l["prep_note"])}</small></td><td>{l["quantity"]}</td><td>{l["quantity"]*l["unit_price"]:,} đ</td></tr>' for l in ticket['lines'])
        return f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Phiếu CF{ticket_id:04}</title>
        <style>body{{font:16px Arial;max-width:560px;margin:30px auto;color:#203a30}}td,th{{padding:12px 5px;text-align:left;border-bottom:1px solid #ddd}}table{{width:100%}}small{{color:#666}}@media print{{button{{display:none}}}}</style>
        <h1>CafeFlow · CF{ticket_id:04}</h1><p>{e(ticket['customer'])} · {e(ticket['channel'])}</p>
        <p>{e(datetime.fromtimestamp(ticket['created_at'],LOCAL_TZ).strftime('%d/%m/%Y %H:%M'))} · {e(STATUS[ticket['status']])}</p>
        <p>{e(ticket['note'])}</p><table><tr><th>Món</th><th>Ly</th><th>Thành tiền</th></tr>{rows}</table>
        <h2>Tổng giá trị: {ticket['total']:,} đ</h2><p>Phiếu nhận đơn tham khảo. Không xác nhận thanh toán.</p><button onclick="window.print()">In phiếu</button></html>'''


def csv_safe(value):
    # Spreadsheet viewers must treat customer-supplied text as text, not formulas.
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):return "'"+value
    return value
