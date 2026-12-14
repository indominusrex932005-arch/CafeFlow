import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch
from cafeflow.storage import Store
from cafeflow.gui import App


class OperationsGuiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=tk.Tk();self.root.withdraw()
        self.store=Store(Path(self.temp.name)/'test.db');self.app=App(self.root,self.store)
        self.ui=self.app.operations_ui;self.errors=[];self.app.error=lambda error:self.errors.append(str(error))

    def tearDown(self):self.app.close();self.temp.cleanup()

    def test_cashier_barista_delivery_and_journal(self):
        self.ui.customer.set('Bàn 7');self.ui.add_cart_line()
        self.ui.drink.set(list(self.ui.drink_map)[1]);self.ui.prep_note.set('Ít đá');self.ui.add_cart_line()
        self.ui.submit_ticket();self.root.update();tid=self.ui.ops.tickets()[0]['id']
        self.assertEqual(len(self.ui.ops.lines(tid)),2)
        for _ in range(2):
            self.app.show('Quầy pha chế');self.ui.start_job(1)
            with patch('cafeflow.operations_gui.messagebox.askyesno',return_value=True):self.ui.finish_job(1)
        self.app.show('Thu ngân');self.ui.ticket_tree.selection_set(str(tid));self.ui.serve_ticket()
        self.app.show('Theo dõi ca');self.root.update()
        self.assertEqual(self.ui.ops.ticket(tid)['status'],'served');self.assertEqual(self.errors,[])
        self.assertGreater(len(self.ui.event_tree.get_children()),4)

    def test_invalid_order_stays_in_cart_and_can_be_corrected(self):
        self.ui.add_cart_line();self.ui.submit_ticket();self.assertEqual(len(self.errors),1)
        self.assertEqual(len(self.ui.cart),1);self.ui.customer.set('Mang đi A');self.ui.submit_ticket()
        self.assertEqual(len(self.ui.ops.tickets()),1)

    def test_menu_sold_out_updates_cashier_choices(self):
        first=list(self.ui.all_drink_map)[0];did=self.ui.all_drink_map[first]
        self.ui.availability_drink.set(first);self.ui.change_available(False)
        self.assertNotIn(did,self.ui.drink_map.values())
        self.ui.change_available(True);self.assertIn(did,self.ui.drink_map.values())

    def test_demo_adds_bills_does_not_erase_experiment_or_live_history(self):
        self.ui.load_live_demo();self.ui.load_live_demo()
        self.assertEqual(len(self.ui.ops.tickets()),12);self.assertEqual(self.errors,[])


if __name__=='__main__':unittest.main()
