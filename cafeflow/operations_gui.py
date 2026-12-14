"""Cashier, barista and shift views sharing one local Operations service."""
import csv
import time
import tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
from datetime import datetime
from pathlib import Path
from .operations import Operations,STATUS,POLICIES,CHANNELS,LOCAL_TZ

BG='#F5F3EE';INK='#253A33';GREEN='#23654D';MUTED='#69756F'


def clock_text(value):return datetime.fromtimestamp(value,LOCAL_TZ).strftime('%H:%M:%S') if value is not None else '—'
def money(value):return f'{value:,}'.replace(',','.')+' đ'
def minutes(seconds):return f'{max(0,seconds)/60:.1f} phút'


class OperationsUI:
    def __init__(self, app):
        self.app=app;self.root=app.root;self.ops=Operations(app.store)
        self.cart=[];self.editing=None;self.tick_job=None;self.selected_ticket=None
        self.last_revision=-1;self.last_menu=None;self.refresh_due=0
        self.build_cashier();self.build_barista();self.build_shift()
        self.refresh();self.tick_job=self.root.after(1000,self.tick)

    def text(self,parent,value,bold=False,size=10,**kw):
        return tk.Label(parent,text=value,bg=kw.pop('bg','white'),fg=kw.pop('fg',INK),font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)

    def card(self,page):
        panel=self.app.card(page);panel.pack(fill='x',pady=(0,10));return panel

    def row(self,panel):
        row=tk.Frame(panel,bg='white');row.pack(fill='x',padx=12,pady=8);return row

    def button(self,row,text,action,primary=False):
        b=ttk.Button(row,text=text,command=action,style='Primary.TButton' if primary else 'TButton');b.pack(side='left',padx=(0,6));return b

    def field(self,row,title,var,width=15,values=None):
        self.text(row,title,size=9).pack(side='left',padx=(0,5))
        control=ttk.Combobox(row,textvariable=var,values=values,state='readonly',width=width) if values is not None else ttk.Entry(row,textvariable=var,width=width)
        control.pack(side='left',padx=(0,12));return control

    def note(self,parent,text):
        w=self.text(parent,text,size=9,fg=MUTED,anchor='w',justify='left',wraplength=880,bg=BG)
        w.pack(fill='x',pady=(0,8));return w

    def run(self,action):
        try:
            result=action();self.refresh(force=True);return result
        except (ValueError,OSError) as exc:self.app.error(exc)

    def build_cashier(self):
        p=self.app.page('Thu ngân')
        self.note(p,'Nhận hóa đơn nhiều món → Chờ pha → Đang pha → Sẵn sàng giao → Đã giao. Dữ liệu vận hành tách riêng bộ đơn thực nghiệm.')
        panel=self.card(p)
        self.customer=tk.StringVar();self.channel=tk.StringVar(value='Mang đi');self.priority=tk.StringVar(value='5')
        self.target=tk.StringVar(value='15');self.ticket_note=tk.StringVar();self.drink=tk.StringVar();self.qty=tk.StringVar(value='1');self.prep_note=tk.StringVar()
        row=self.row(panel)
        self.field(row,'Khách / bàn',self.customer,19);self.field(row,'Hình thức',self.channel,11,CHANNELS)
        self.field(row,'Ưu tiên 1–10',self.priority,3);self.field(row,'Mục tiêu (phút)',self.target,4)
        row=self.row(panel);self.field(row,'Ghi chú đơn',self.ticket_note,65)
        row=self.row(panel);self.drink_combo=self.field(row,'Món',self.drink,24,[])
        self.field(row,'Ly',self.qty,3);self.field(row,'Ghi chú món',self.prep_note,23)
        self.button(row,'+ Thêm món',self.add_cart_line)
        holder=tk.Frame(panel,bg='white');holder.pack(fill='x',padx=12)
        self.cart_tree=self.app.tree(holder,[('drink','Món',210),('qty','Ly',45),('note','Ghi chú pha',210),('price','Thành tiền',110)],height=3)
        row=self.row(panel);self.button(row,'Bỏ món đã chọn',self.remove_cart_line)
        self.save_button=self.button(row,'Nhận đơn',self.submit_ticket,True);self.button(row,'Hủy nhập / Làm mới',self.clear_cart)
        self.cart_total=self.text(row,'0 đ',bold=True);self.cart_total.pack(side='right')
        bar=tk.Frame(p,bg=BG);bar.pack(fill='x',pady=(0,8))
        self.ticket_filter=tk.StringVar(value='Đang xử lý');self.field(bar,'Hiển thị',self.ticket_filter,17,['Đang xử lý','Tất cả','Sẵn sàng giao','Đã giao','Đã hủy'])
        self.ticket_filter.trace_add('write',lambda *_:self.refresh(force=True))
        self.button(bar,'Sửa đơn chờ',self.edit_ticket);self.button(bar,'Hủy đơn chờ',self.cancel_ticket)
        self.button(bar,'Đã giao khách',self.serve_ticket,True);self.button(bar,'Xuất phiếu',self.export_receipt)
        self.button(bar,'Xem đơn',self.ticket_details)
        panel=self.app.card(p);panel.pack(fill='both',expand=True)
        self.ticket_tree=self.app.tree(panel,[('id','Phiếu',75),('customer','Khách / bàn',140),('channel','Hình thức',90),('qty','Ly',45),('status','Trạng thái',145),('eta','Xong dự kiến',105),('due','Mục tiêu',95),('price','Giá trị',100)],height=5)
        self.ticket_tree.bind('<<TreeviewSelect>>',lambda _:self.show_detail())
        self.ticket_tree.bind('<Double-1>',lambda _:self.ticket_details())
        self.detail=self.note(p,'Chọn một hóa đơn để xem các món và ghi chú.');self.detail.configure(wraplength=880,height=2)
        self.detail.pack_forget();self.detail.pack(before=panel,side='bottom',fill='x',pady=(4,2))

    def add_cart_line(self):
        def action():
            did=self.drink_map.get(self.drink.get())
            if not did:raise ValueError('Chọn đồ uống đang bán.')
            parsed=self.ops._validate_lines([dict(drink_id=did,quantity=self.qty.get(),prep_note=self.prep_note.get())])[0]
            self.cart.append(dict(drink_id=parsed[0],drink_name=parsed[1],quantity=parsed[3],unit_price=parsed[4],prep_note=parsed[5]))
            self.qty.set('1');self.prep_note.set('');self.draw_cart()
        self.run(action)

    def remove_cart_line(self):
        selected=self.cart_tree.selection()
        for i in sorted([int(i) for i in selected],reverse=True):self.cart.pop(i)
        self.draw_cart()

    def draw_cart(self):
        self.cart_tree.delete(*self.cart_tree.get_children())
        for i,line in enumerate(self.cart):self.cart_tree.insert('', 'end',iid=str(i),values=(line['drink_name'],line['quantity'],line['prep_note'],money(line['quantity']*line['unit_price'])))
        self.cart_total.configure(text=money(sum(l['quantity']*l['unit_price'] for l in self.cart)))

    def clear_cart(self):
        self.cart=[];self.editing=None;self.customer.set('');self.ticket_note.set('');self.prep_note.set('');self.qty.set('1');self.priority.set('5');self.target.set('15')
        self.save_button.configure(text='Nhận đơn');self.draw_cart()

    def submit_ticket(self):
        def action():
            tid=self.ops.save_ticket(self.customer.get(),self.channel.get(),self.ticket_note.get(),self.priority.get(),self.target.get(),self.cart,self.editing)
            self.clear_cart();self.app.status.set(f'Đã lưu phiếu CF{tid:04}. Quầy pha chế đã nhận hàng đợi mới.')
        self.run(action)

    def selected(self):
        ids=self.ticket_tree.selection()
        if not ids:raise ValueError('Chọn hóa đơn trong bảng trước.')
        ticket=self.ops.ticket(int(ids[0]))
        if not ticket:raise ValueError('Hóa đơn không còn tồn tại.')
        return ticket

    def edit_ticket(self):
        def action():
            t=self.selected()
            if t['status']!='waiting':raise ValueError('Chỉ sửa được đơn chưa bắt đầu pha.')
            self.editing=t['id'];self.customer.set(t['customer']);self.channel.set(t['channel']);self.ticket_note.set(t['note'])
            self.priority.set(str(t['priority']));self.target.set(str(t['target_minutes']))
            self.cart=[dict(l) for l in t['lines']];self.save_button.configure(text=f'Lưu sửa CF{t["id"]:04}');self.draw_cart()
            self.app.status.set('Đang sửa đơn chờ. Có thể bỏ món và thêm lại; ghi nhận khi bấm Lưu sửa.')
        self.run(action)

    def cancel_ticket(self):
        def action():
            t=self.selected()
            if t['status']!='waiting':raise ValueError('Đơn đã pha không thể hủy cả hóa đơn trong phiên bản này.')
            reason=simpledialog.askstring('Hủy đơn chờ',f'Lý do hủy CF{t["id"]:04}:',parent=self.root)
            if reason is not None:self.ops.cancel_ticket(t['id'],reason)
        self.run(action)

    def serve_ticket(self):
        def action():
            t=self.selected();self.ops.serve_ticket(t['id']);self.app.status.set(f'Đã giao CF{t["id"]:04} cho {t["customer"]}.')
        self.run(action)

    def show_detail(self):
        try:
            t=self.selected();lines='; '.join(f'{l["quantity"]}× {l["drink_name"]} [{STATUS[l["status"]]}]'+(f' ({l["prep_note"]})' if l['prep_note'] else '') for l in t['lines'])
            text=f'CF{t["id"]:04} · {lines}\nGhi chú: {t["note"] or "—"}'+(f' · Hủy: {t["cancel_reason"]}' if t['cancel_reason'] else '')
            self.detail.configure(text=text[:210]+('… Bấm Xem đơn để đọc đủ.' if len(text)>210 else ''))
        except ValueError:self.detail.configure(text='Chọn hóa đơn để xem món và ghi chú.')

    def ticket_details(self):
        def action():
            t=self.selected();self.show_lines(f'CF{t["id"]:04} · {STATUS[t["status"]]}',t['lines'])
        self.run(action)

    def export_receipt(self):
        def action():
            t=self.selected();path=filedialog.asksaveasfilename(parent=self.root,title='Lưu phiếu nhận đơn',initialfile=f'CF{t["id"]:04}.html',defaultextension='.html',filetypes=[('Phiếu HTML','*.html')])
            if path:Path(path).write_text(self.ops.receipt_html(t['id']),encoding='utf-8');self.app.status.set('Đã lưu phiếu. Mở bằng trình duyệt và Ctrl+P để in; phiếu không xác nhận thanh toán.')
        self.run(action)

    def build_barista(self):
        p=self.app.page('Quầy pha chế')
        self.note(p,'Đề xuất cập nhật theo đơn mới; lượt đang pha được giữ nguyên. Hoàn thành cần nhân viên xác nhận, không tự đổi trạng thái theo đồng hồ.')
        panel=self.card(p);config=self.ops.config()
        self.policy=tk.StringVar(value=config['algorithm']);self.live_aging=tk.StringVar(value=str(config['aging']))
        self.live_factor=tk.StringVar(value=str(config['factor']));self.live_max_lines=tk.StringVar(value=str(config['max_lines']))
        self.live_max_cups=tk.StringVar(value=str(config['max_cups']));self.live_stations=tk.StringVar(value=str(config['stations']))
        self.live_batch=tk.BooleanVar(value=config['batching'])
        row=self.row(panel);self.field(row,'Chính sách',self.policy,21,POLICIES);self.field(row,'Quầy',self.live_stations,3,['1','2','3','4'])
        self.field(row,'Aging (s)',self.live_aging,5);ttk.Checkbutton(row,text='Gộp món tương thích',variable=self.live_batch).pack(side='left')
        row=self.row(panel);self.field(row,'Hệ số gộp',self.live_factor,5);self.field(row,'Dòng/mẻ',self.live_max_lines,3);self.field(row,'Ly/mẻ',self.live_max_cups,3)
        self.button(row,'Áp dụng cấu hình',self.apply_config,True)
        self.text(row,'Hệ số là ước tính cần đo tại quán.',size=9,fg=MUTED).pack(side='left')
        station_row=tk.Frame(p,bg=BG);station_row.pack(fill='x',pady=(0,8));self.station_cards=[]
        for station in range(1,5):
            card=self.app.card(station_row);card.grid(row=0,column=station-1,sticky='nsew',padx=(0,6));station_row.columnconfigure(station-1,weight=1,uniform='station')
            self.text(card,f'QUẦY {station}',bold=True,size=10).pack(anchor='w',padx=10,pady=(8,3))
            content=self.text(card,'',size=9,anchor='w',justify='left',wraplength=170);content.pack(fill='x',padx=10)
            controls=tk.Frame(card,bg='white');controls.pack(fill='x',padx=6,pady=(5,0))
            start=ttk.Button(controls,text='Bắt đầu',command=lambda s=station:self.start_job(s),width=8);start.pack(side='left',fill='x',expand=True,padx=(0,3))
            finish=ttk.Button(controls,text='Xong lượt',command=lambda s=station:self.finish_job(s),width=8);finish.pack(side='left',fill='x',expand=True)
            ttk.Button(card,text='Xem món / ghi chú',command=lambda s=station:self.job_details(s)).pack(fill='x',padx=6,pady=(4,6))
            self.station_cards.append((content,start,finish))
        self.live_hint=self.note(p,'')
        panel=self.app.card(p);panel.pack(fill='both',expand=True)
        self.queue_tree=self.app.tree(panel,[('id','Dòng',55),('ticket','Phiếu',75),('customer','Khách / bàn',110),('drink','Món',145),('qty','Ly',40),('note','Ghi chú pha',170),('wait','Đã chờ',75),('eta','Xong dự kiến',100)],height=5)
        self.queue_tree.bind('<Double-1>',lambda _:self.line_details())
        self.live_canvas=tk.Canvas(p,bg='white',height=88,highlightthickness=1,highlightbackground='#DDDCD4');self.live_canvas.pack(fill='x',pady=(8,0))
        self.live_canvas.bind('<Configure>',lambda _:self.refresh(force=True))

    def apply_config(self):
        self.run(lambda:self.ops.save_config(self.policy.get(),self.live_aging.get(),self.live_batch.get(),self.live_factor.get(),self.live_max_lines.get(),self.live_max_cups.get(),self.live_stations.get()))

    def start_job(self,station):
        def action():
            jid=self.ops.start_next(station);self.app.status.set(f'Quầy {station} bắt đầu mẻ {jid}. Đơn mới sẽ được xếp vào phần còn chờ.')
        self.run(action)

    def job_details(self,station):
        def action():
            job=next((j for j in self.ops.active_jobs() if j['station']==station),None)
            if job:lines=[l for l in self.ops.lines() if l['job_id']==job['id']]
            else:
                rec=self.ops.recommend(station)
                lines=[l for l in self.ops.lines() if rec and l['id'] in rec.line_ids]
            if not lines:raise ValueError('Quầy chưa có lượt hoặc món chờ.')
            self.show_lines(f'Quầy {station} · '+('Đang pha' if job else 'Đề xuất chung, chưa nhận việc'),lines)
        self.run(action)

    def show_lines(self,title,lines):
        window=tk.Toplevel(self.root);window.title(title);window.geometry('660x400');window.transient(self.root)
        text=tk.Text(window,wrap='word',font=('Segoe UI',12),padx=18,pady=18)
        scroll=ttk.Scrollbar(window,command=text.yview);scroll.pack(side='right',fill='y');text.configure(yscrollcommand=scroll.set);text.pack(fill='both',expand=True)
        for line in lines:
            text.insert('end',f'CF{line["ticket_id"]:04} · {line["customer"]} · {line["channel"]}\n{line["quantity"]} × {line["drink_name"]}\nGhi chú món: {line["prep_note"] or "Tiêu chuẩn"}\nGhi chú hóa đơn: {line["ticket_note"] or "—"}\n\n')
        text.configure(state='disabled');ttk.Button(window,text='Đóng',command=window.destroy).pack(pady=8)

    def line_details(self):
        ids=self.queue_tree.selection()
        if ids:self.show_lines('Chi tiết món đang chờ',[l for l in self.ops.lines() if l['id']==int(ids[0])])

    def finish_job(self,station):
        def action():
            job=next((j for j in self.ops.active_jobs() if j['station']==station),None)
            if not job:raise ValueError('Quầy chưa có lượt pha.')
            if self.ops.clock()+2<job['expected_finish']:
                if not messagebox.askyesno('Xác nhận đã pha xong','Lượt pha đang sớm hơn dự kiến. Tất cả món trong lượt này đã thực sự xong?',parent=self.root):return
            self.ops.finish_job(job['id']);self.app.status.set('Đã hoàn thành lượt pha. Hóa đơn đủ món sẽ chuyển Sẵn sàng giao.')
        self.run(action)

    def build_shift(self):
        p=self.app.page('Theo dõi ca')
        self.note(p,'Số liệu hôm nay lấy từ thời điểm thao tác thực. Giá trị đã giao không phải doanh thu đã thanh toán. Nhật ký lưu cả các ngày trước.')
        panel=self.card(p);row=self.row(panel);self.shift_stats=self.text(row,'',bold=True,size=11,justify='left');self.shift_stats.pack(side='left')
        row=self.row(panel);self.button(row,'Xuất nhật ký CSV / JSON',self.export_log,True)
        self.button(row,'Sao lưu dữ liệu',self.backup);self.button(row,'Nạp 6 hóa đơn demo',self.load_live_demo)
        self.text(row,'Demo thêm đơn mới, không xóa dữ liệu đang có.',size=9,fg=MUTED).pack(side='left')
        panel=self.card(p);row=self.row(panel)
        self.text(row,'Tình trạng bán món',bold=True).pack(side='left',padx=(0,12))
        self.availability_drink=tk.StringVar();self.availability_combo=self.field(row,'',self.availability_drink,32,[])
        self.button(row,'Tạm hết món',lambda:self.change_available(False));self.button(row,'Mở bán lại',lambda:self.change_available(True))
        self.availability_label=self.text(panel,'',fg=MUTED,size=9,anchor='w',wraplength=880);self.availability_label.pack(fill='x',padx=12,pady=(0,10))
        panel=self.app.card(p);panel.pack(fill='both',expand=True)
        self.event_tree=self.app.tree(panel,[('at','Thời điểm',110),('action','Thao tác',170),('ticket','Phiếu',80),('detail','Chi tiết',500)],height=10)
        self.note(p,'Phạm vi: một laptop, 1–4 quầy độc lập. Chưa quản lý máy pha/nguyên liệu dùng chung, thanh toán hoặc đồng bộ hai máy. Batching chỉ gộp khi loại món, thời gian và ghi chú giống nhau.')

    def change_available(self,available):
        def action():
            did=self.all_drink_map.get(self.availability_drink.get())
            if not did:raise ValueError('Chọn món cần cập nhật.')
            self.ops.set_available(did,available);self.app.status.set('Đã cập nhật tình trạng bán. Các món đã nhận vẫn ở hàng đợi.')
        self.run(action)

    def load_live_demo(self):
        def action():
            drinks=[d for d in self.app.store.drinks() if d.id not in self.ops.unavailable()]
            if len(drinks)<3:raise ValueError('Cần ít nhất 3 món đang bán để tạo demo.')
            for i in range(6):
                lines=[dict(drink_id=drinks[i%3].id,quantity=1,prep_note='Ít đường' if i==4 else '')]
                if i in (0,2):lines.append(dict(drink_id=drinks[(i+1)%3].id,quantity=1,prep_note=''))
                self.ops.save_ticket(f'Demo bàn {i+1}',CHANNELS[i%2],'',2 if i==5 else 5,10,lines)
            self.app.status.set('Đã thêm 6 hóa đơn demo, có đơn nhiều món và ghi chú khác nhau. Vào Quầy pha chế để bắt đầu.')
        self.run(action)

    def export_log(self):
        def action():
            parent=filedialog.askdirectory(parent=self.root,title='Chọn nơi lưu nhật ký')
            if not parent:return
            base=Path(parent)/datetime.now().strftime('CafeFlow_Van_hanh_%Y%m%d_%H%M%S');folder=base;n=2
            while folder.exists():folder=base.with_name(base.name+f'_{n}');n+=1
            self.ops.export(folder);self.app.status.set(f'Đã xuất nhật ký: {folder}')
        self.run(action)

    def backup(self):
        def action():
            import sqlite3
            path=filedialog.asksaveasfilename(parent=self.root,title='Sao lưu SQLite',initialfile=datetime.now().strftime('CafeFlow_backup_%Y%m%d_%H%M%S.db'),defaultextension='.db',filetypes=[('SQLite','*.db')])
            if not path:return
            if Path(path).resolve()==self.app.store.path.resolve():raise ValueError('Chọn file khác cơ sở dữ liệu đang chạy.')
            dest=sqlite3.connect(path)
            try:self.app.store.db.backup(dest)
            finally:dest.close()
            self.app.status.set(f'Đã sao lưu dữ liệu: {path}')
        self.run(action)

    def sync_menu(self):
        drinks=self.app.store.drinks();unavailable=self.ops.unavailable()
        self.drink_map={f'#{d.id} · {d.name}':d.id for d in drinks if d.id not in unavailable}
        self.all_drink_map={f'#{d.id} · {d.name}':d.id for d in drinks}
        self.drink_combo.configure(values=list(self.drink_map));self.availability_combo.configure(values=list(self.all_drink_map))
        if self.drink.get() not in self.drink_map:self.drink.set(next(iter(self.drink_map),''))
        if self.availability_drink.get() not in self.all_drink_map:self.availability_drink.set(next(iter(self.all_drink_map),''))
        self.availability_label.configure(text='Tạm hết: '+(', '.join(d.name for d in drinks if d.id in unavailable) or 'Không có'))

    def update_tree(self,tree,rows):
        selection=tree.selection();scroll=tree.yview()
        tree.delete(*tree.get_children())
        for iid,values,tag in rows:tree.insert('','end',iid=str(iid),values=values,tags=(tag,))
        retained=[s for s in selection if tree.exists(s)]
        if retained:tree.selection_set(retained)
        if scroll:tree.yview_moveto(scroll[0])

    def refresh(self,force=False):
        if not hasattr(self,'event_tree'):return
        self.sync_menu();now=self.ops.clock();config=self.ops.config()
        plan=self.ops.plan(now);etas={lid:part.finish for part in plan for lid in part.line_ids}
        tickets=self.ops.tickets();choice=self.ticket_filter.get();rows=[]
        for t in tickets:
            status=t['status']
            if choice=='Đang xử lý' and status in ('served','cancelled'):continue
            if choice not in ('Đang xử lý','Tất cả') and STATUS[status]!=choice:continue
            eta=max([etas.get(l['id'],l['finished_at'] or now) for l in t['lines']]+[now]) if status not in ('served','cancelled') else None
            overdue=status not in ('ready','served','cancelled') and now>t['created_at']+t['target_minutes']*60
            rows.append((t['id'],(f'CF{t["id"]:04}',t['customer'],t['channel'],t['cups'],STATUS[status]+(' · Trễ' if overdue else ''),clock_text(eta) if status not in ('ready','served','cancelled') else '—',clock_text(t['created_at']+t['target_minutes']*60),money(t['total'])),'late' if overdue else status))
        self.ticket_tree.tag_configure('late',background='#FFF0D8');self.ticket_tree.tag_configure('ready',background='#E0F1E3')
        self.update_tree(self.ticket_tree,rows);self.show_detail()
        waiting=self.ops.lines(waiting=True);waiting.sort(key=lambda line:next((part.start for part in plan if line['id'] in part.line_ids),now))
        rows=[(l['id'],(l['id'],f'CF{l["ticket_id"]:04}',l['customer'],l['drink_name'],l['quantity'],l['prep_note'] or l['ticket_note'] or '—',minutes(now-l['created_at']),clock_text(etas.get(l['id']))),'') for l in waiting]
        self.update_tree(self.queue_tree,rows)
        active={j['station']:j for j in self.ops.active_jobs()};all_lines=self.ops.lines()
        for station,(content,start,finish) in enumerate(self.station_cards,1):
            job=active.get(station)
            if station>config['stations']:
                content.configure(text='Chưa mở quầy',fg=MUTED);start.configure(state='disabled');finish.configure(state='disabled')
            elif job:
                current=[l for l in all_lines if l['job_id']==job['id']]
                summary=', '.join(f'CF{l["ticket_id"]:04}' for l in current)
                delta=job['expected_finish']-now
                details=current[0]['drink_name']+' · '+(current[0]['prep_note'] or current[0]['ticket_note'] or 'Tiêu chuẩn')[:28]
                content.configure(text=f'Mẻ {job["id"]} · {sum(l["quantity"] for l in current)} ly\n{details}\n{summary}\n'+(f'Còn dự kiến {minutes(delta)}' if delta>=0 else f'Quá dự kiến {minutes(-delta)}'),fg=GREEN if delta>=0 else '#A35E11')
                start.configure(state='disabled');finish.configure(state='normal')
            else:
                rec=self.ops.recommend(station,now)
                current=[l for l in all_lines if rec and l['id'] in rec.line_ids]
                content.configure(text=('Đề xuất chung: '+current[0]['drink_name']+f'\n{sum(l["quantity"] for l in current)} ly · {len(current)} dòng\n'+(current[0]['prep_note'] or current[0]['ticket_note'] or 'Tiêu chuẩn')[:28]+f'\nKhoảng {minutes(rec.duration)}') if rec else 'Quầy rảnh\nChưa có món chờ',fg=INK)
                start.configure(state='normal' if rec else 'disabled');finish.configure(state='disabled')
        warning=' Có lượt pha quá dự kiến: giờ xong còn lại có thể lệch.' if any(j['expected_finish']<now for j in active.values()) else ''
        self.live_hint.configure(text=f'{len(waiting)} dòng chờ · {config["stations"]} quầy · {config["algorithm"]} · Gộp {"bật" if config["batching"] else "tắt"}. Giờ xong là ước tính, không phải cam kết.'+warning)
        self.draw_plan(plan,now,config)
        summary=self.ops.summary(now)
        self.shift_stats.configure(text=f'HÔM NAY · {summary["tickets"]} hóa đơn    Chờ {summary["waiting"]}    Đang pha {summary["brewing"]}    Sẵn sàng {summary["ready"]}    Đã giao {summary["served"]}    Hủy {summary["cancelled"]}\nGiá trị đã giao: {money(summary["served_value"])}    Nhận → Giao TB: {minutes(summary["average_delivery"])}')
        self.update_tree(self.event_tree,[(e['id'],(clock_text(e['at']),e['action'],f'CF{e["ticket_id"]:04}' if e['ticket_id'] else '—',e['detail']),'') for e in self.ops.events()])
        self.last_revision=self.ops.revision

    def draw_plan(self,plan,now,config):
        c=self.live_canvas;c.delete('all');width=max(760,c.winfo_width());h=22+config['stations']*18;c.configure(height=h)
        end=max([part.finish for part in plan]+[now+60]);span=end-now
        c.create_text(8,10,anchor='w',text='LỊCH DỰ KIẾN · Xanh: đang pha · Vàng: còn chờ',font=('Segoe UI',9),fill=MUTED)
        for s in range(1,config['stations']+1):c.create_text(8,24+(s-1)*18,anchor='nw',text=f'Q{s}',font=('Segoe UI',8),fill=INK)
        for part in plan:
            left=40+max(0,part.start-now)/span*(width-55);right=40+(part.finish-now)/span*(width-55)
            top=24+(part.station-1)*18
            c.create_rectangle(left,top,max(left+1,right),top+14,fill=GREEN if part.active else '#B1854D',outline='white')
        c.create_text(width-8,10,anchor='e',text=f'Đến {clock_text(end)}',font=('Segoe UI',8),fill=MUTED)

    def tick(self):
        try:
            self.refresh_due+=1
            if self.app.current in ('Thu ngân','Quầy pha chế','Theo dõi ca') and self.refresh_due>=3:
                self.refresh_due=0;self.refresh()
        finally:self.tick_job=self.root.after(1000,self.tick)

    def close(self):
        if self.tick_job:
            self.root.after_cancel(self.tick_job);self.tick_job=None
