import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from cafeflow.storage import Store
from cafeflow.operations import Operations


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'cafe.db'
        self.store=Store(self.path);self.now=1800000000.;self.ops=Operations(self.store,lambda:self.now)
        self.drinks=self.store.drinks()

    def tearDown(self):self.store.close();self.temp.cleanup()

    def order(self,items=None,priority=5,customer='Bàn 1',note=''):
        return self.ops.save_ticket(customer,'Tại bàn',note,priority,15,
            items or [dict(drink_id=self.drinks[0].id,quantity=1,prep_note='')])

    def config(self,**overrides):
        config=self.ops.config();config.update(overrides);self.ops.save_config(**config)

    def test_full_multidrink_bill_is_ready_only_after_every_line(self):
        tid=self.order([dict(drink_id=d.id,quantity=1) for d in self.drinks[:2]])
        self.assertEqual(self.ops.ticket(tid)['total'],55000)
        jid=self.ops.start_next(1);self.assertEqual(self.ops.ticket(tid)['status'],'brewing')
        self.now+=65;self.ops.finish_job(jid)
        self.assertEqual(self.ops.ticket(tid)['status'],'brewing')
        with self.assertRaises(ValueError):self.ops.serve_ticket(tid)
        jid=self.ops.start_next(1);self.now+=95;self.ops.finish_job(jid)
        self.assertEqual(self.ops.ticket(tid)['status'],'ready')
        self.now+=10;self.ops.serve_ticket(tid)
        self.assertEqual(self.ops.ticket(tid)['status'],'served')
        self.assertEqual(self.ops.summary()['served_value'],55000)
        self.assertEqual(self.ops.summary()['average_delivery'],170)

    def test_clock_does_not_auto_complete_real_work(self):
        tid=self.order();jid=self.ops.start_next(1);self.now+=999
        self.assertEqual(self.ops.ticket(tid)['status'],'brewing')
        self.assertEqual(self.ops.active_jobs()[0]['id'],jid)

    def test_new_order_replans_pending_without_interrupting_current_job(self):
        self.config(algorithm='SJF',batching=False)
        a=self.order([dict(drink_id=self.drinks[4].id,quantity=1)])
        jid=self.ops.start_next(1);self.now+=20
        b=self.order([dict(drink_id=self.drinks[1].id,quantity=1)])
        c=self.order([dict(drink_id=self.drinks[0].id,quantity=1)])
        plan=self.ops.plan();lookup={l['id']:l['ticket_id'] for l in self.ops.lines()}
        self.assertEqual(self.ops.active_jobs()[0]['id'],jid)
        self.assertEqual([lookup[p.line_ids[0]] for p in plan],[a,c,b])
        self.assertEqual(plan[1].start,1800000180.)

    def test_different_preparation_notes_never_share_a_batch(self):
        a=self.order([dict(drink_id=1,quantity=1,prep_note='Ít đường')])
        b=self.order([dict(drink_id=1,quantity=1,prep_note='Không đường')])
        c=self.order([dict(drink_id=1,quantity=2,prep_note='Ít đường')])
        self.ops.start_next(1);lines=self.ops.lines()
        self.assertEqual({l['ticket_id'] for l in lines if l['status']=='brewing'},{a,c})
        self.assertEqual(self.ops.active_jobs()[0]['expected_duration'],150)
        self.assertEqual(self.ops.ticket(b)['status'],'waiting')

    def test_ticket_wide_notes_also_prevent_incompatible_batching(self):
        self.order(note='Dị ứng sữa');self.order(note='')
        self.assertEqual(len(self.ops.recommend(1).line_ids),1)

    def test_total_cup_and_line_limits_apply(self):
        self.config(max_cups=3,max_lines=2)
        self.order([dict(drink_id=1,quantity=2)])
        self.order([dict(drink_id=1,quantity=2)])
        self.order([dict(drink_id=1,quantity=1)])
        dispatch=self.ops.recommend(1);selected=[l for l in self.ops.lines() if l['id'] in dispatch.line_ids]
        self.assertEqual(sum(l['quantity'] for l in selected),3);self.assertEqual(len(selected),2)
        with self.assertRaises(ValueError):self.order([dict(drink_id=1,quantity=4)])
        with self.assertRaises(ValueError):self.config(max_cups=1)

    def test_two_stations_do_not_assign_same_line(self):
        self.config(stations=2,batching=False)
        self.order();self.order();self.ops.start_next(1);self.ops.start_next(2)
        jobs=self.ops.active_jobs();self.assertEqual(len(jobs),2)
        lines=self.ops.lines();self.assertEqual(len({l['job_id'] for l in lines}),2)
        with self.assertRaises(ValueError):self.ops.start_next(1)
        with self.assertRaises(ValueError):self.config(stations=1)

    def test_snapshot_and_active_job_survive_app_restart(self):
        tid=self.order();jid=self.ops.start_next(1);self.store.close()
        self.store=Store(self.path);self.ops=Operations(self.store,lambda:self.now)
        self.assertEqual(self.ops.ticket(tid)['status'],'brewing')
        self.assertEqual(self.ops.active_jobs()[0]['id'],jid)
        self.store.save_drink('Tên mới',999,100000,1)
        self.assertEqual(self.ops.lines(tid)[0]['unit_seconds'],60)

    def test_edit_is_atomic_and_only_allowed_before_work_starts(self):
        tid=self.order();original=self.ops.ticket(tid)
        with self.assertRaises(ValueError):self.ops.save_ticket('Bàn 2','Tại bàn','',5,15,[dict(drink_id=999,quantity=1)],tid)
        self.assertEqual(self.ops.ticket(tid),original)
        self.ops.save_ticket('Bàn 2','Mang đi','Ít đá',3,10,[dict(drink_id=2,quantity=2)],tid)
        self.assertEqual(self.ops.ticket(tid)['created_at'],original['created_at'])
        self.ops.start_next(1)
        with self.assertRaises(ValueError):self.ops.save_ticket('Bàn 3','Mang đi','',3,10,[dict(drink_id=1,quantity=1)],tid)

    def test_cancel_preserves_audit_and_excludes_pending_work(self):
        tid=self.order();self.ops.cancel_ticket(tid,'Khách đổi ý')
        self.assertEqual(self.ops.ticket(tid)['status'],'cancelled')
        self.assertEqual(self.ops.plan(),[])
        self.assertTrue(any(e['action']=='Hủy đơn' for e in self.ops.events()))
        self.assertEqual(self.ops.summary()['served_value'],0)
        with self.assertRaises(ValueError):self.ops.serve_ticket(tid)

    def test_started_ticket_cannot_be_cancelled_or_served_twice(self):
        tid=self.order();jid=self.ops.start_next(1)
        with self.assertRaises(ValueError):self.ops.cancel_ticket(tid,'Hủy')
        self.now+=60;self.ops.finish_job(jid);self.ops.serve_ticket(tid)
        with self.assertRaises(ValueError):self.ops.serve_ticket(tid)
        with self.assertRaises(ValueError):self.ops.finish_job(jid)

    def test_unavailable_drink_blocks_new_orders_preserves_accepted_orders(self):
        tid=self.order();self.ops.set_available(1,False)
        with self.assertRaises(ValueError):self.order()
        self.assertIsNotNone(self.ops.recommend(1))
        self.assertEqual(self.ops.ticket(tid)['status'],'waiting')
        self.ops.set_available(1,True);self.order()

    def test_live_aging_includes_the_whole_elapsed_wait(self):
        self.config(batching=False,aging=10)
        first=self.order(priority=10);self.now+=55;second=self.order(priority=9)
        self.assertEqual(self.ops.recommend(1).line_ids[0],self.ops.lines(first)[0]['id'])

    def test_live_data_never_replaces_simulation_input(self):
        old=self.store.make_order('EXPERIMENT',1,2,0,5);self.store.add_order(old)
        self.order();self.ops.start_next(1)
        self.assertEqual(self.store.orders(),[old])
        self.store.clear_orders();self.assertEqual(len(self.ops.tickets()),1)

    def test_export_contains_actual_times_and_receipt_escapes_html(self):
        tid=self.order(customer='<script>test</script>');jid=self.ops.start_next(1)
        self.now+=90;self.ops.finish_job(jid);self.ops.serve_ticket(tid)
        folder=self.ops.export(Path(self.temp.name)/'export')
        data=json.loads((folder/'nhat_ky_van_hanh.json').read_text(encoding='utf-8'))
        self.assertEqual(data['jobs'][0]['finished_at']-data['jobs'][0]['started_at'],90)
        self.assertNotIn('<script>',self.ops.receipt_html(tid))
        with self.assertRaises(FileExistsError):self.ops.export(folder)


if __name__=='__main__':unittest.main()
