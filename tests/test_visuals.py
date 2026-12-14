import unittest
from xml.etree import ElementTree
from cafeflow.models import Order
from cafeflow.scheduling import simulate
from cafeflow.visuals import timeline, gantt_svg, comparison_svg
from cafeflow.experiments import compare


class VisualizationTests(unittest.TestCase):
    def test_timeline_includes_idle_without_distorting_busy_intervals(self):
        orders = [Order("A", 1, "Coffee", 10, 1, 20, 5), Order("B", 1, "Coffee", 10, 1, 60, 5)]
        result = simulate(orders)
        self.assertEqual([(a,b,ids) for a,b,ids,_ in timeline(result)],
                         [(0,20,()), (20,30,("A",)), (30,60,()), (60,70,("B",))])
        self.assertEqual(sum(b-a for a,b,_,_ in timeline(result)), result.finish)

    def test_svg_exports_are_valid_with_non_ascii_and_xml_text(self):
        orders = [Order("A", 1, "Cà phê & trà", 60, 2, 0, 5), Order("B", 1, "Cà phê & trà", 60, 1, 30, 3)]
        experiment = compare(orders)
        for result in experiment.results:
            ElementTree.fromstring(gantt_svg(result))
        ElementTree.fromstring(comparison_svg(experiment))

    def test_empty_gantt_is_valid(self):
        ElementTree.fromstring(gantt_svg(simulate([])))


if __name__ == "__main__":
    unittest.main()
