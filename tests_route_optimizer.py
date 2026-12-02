"""Standalone unit checks for LifeLink-AI route optimisation."""
import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('lifelink_transport', Path(__file__).parent/'app'/'transport.py')
transport=importlib.util.module_from_spec(spec); spec.loader.exec_module(transport)

class RouteOptimizerTests(unittest.TestCase):
    def test_fastest_route_can_differ_from_shortest_distance(self):
        result=transport.find_fastest_route('Pune','Mumbai')
        self.assertEqual(result['distance_km'],380.0)
        self.assertEqual(result['nodes'],['Pune','Nashik','Mumbai'])
        direct=next(x for x in result['alternatives'] if x['nodes']==['Pune','Mumbai'])
        self.assertLess(direct['distance_km'],result['distance_km'])
        self.assertGreater(direct['travel_hours'],result['travel_hours'])

    def test_feasibility_remaining_time(self):
<<<<<<< HEAD
        # Kidney survival limit: 24 to 36 hours (1440 optimal, 2160 max minutes)
        k_res=transport.check_transport_feasibility('Kidney',20.0,0)
        self.assertEqual(k_res['maximum_minutes'],2160)
        self.assertEqual(k_res['optimal_minutes'],1440)
        self.assertEqual(k_res['estimated_minutes'],1200)
        self.assertEqual(k_res['remaining_minutes'],960)
        self.assertTrue(k_res['feasible'])
        self.assertEqual(k_res['status_tier'],'FEASIBLE')

        # Heart survival limit: 4 to 6 hours (240 optimal, 360 max minutes)
        h_res=transport.check_transport_feasibility('Heart',3.0,0)
        self.assertEqual(h_res['maximum_minutes'],360)
        self.assertEqual(h_res['optimal_minutes'],240)
        self.assertTrue(h_res['feasible'])
        self.assertEqual(h_res['status_tier'],'FEASIBLE')

    def test_harvest_time_reduces_available_window(self):
        # Kidney 20h elapsed + 18h travel = 38h > 36h max -> EXCEEDED
        k_exceed=transport.check_transport_feasibility('Kidney',18.0,20.0)
        self.assertEqual(k_exceed['remaining_minutes'],-120.0)
        self.assertFalse(k_exceed['feasible'])
        self.assertEqual(k_exceed['status_tier'],'EXCEEDED')

        # Heart 2.5h elapsed + 2.5h travel = 5.0h -> Borderline within 4-6h max
        h_border=transport.check_transport_feasibility('Heart',2.5,2.5)
        self.assertTrue(h_border['feasible'])
        self.assertEqual(h_border['status_tier'],'BORDERLINE')

        # Heart 2.5h elapsed + 4.0h travel = 6.5h > 6h max -> EXCEEDED
        h_exceed=transport.check_transport_feasibility('Heart',4.0,2.5)
        self.assertFalse(h_exceed['feasible'])
        self.assertEqual(h_exceed['status_tier'],'EXCEEDED')
=======
        result=transport.check_transport_feasibility('Kidney',2.0,0)
        self.assertEqual(result['maximum_minutes'],180)
        self.assertEqual(result['estimated_minutes'],120)
        self.assertEqual(result['remaining_minutes'],60)
        self.assertTrue(result['feasible'])

    def test_harvest_time_reduces_available_window(self):
        result=transport.check_transport_feasibility('Kidney',1.1,2.0)
        self.assertEqual(result['remaining_minutes'],-6.0)
        self.assertFalse(result['feasible'])
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

class TransportScenarioTests(unittest.TestCase):
    def test_mode_comparison_returns_fastest_air_option(self):
        rows=transport.compare_transport_modes(2.0)
        self.assertEqual(rows[0]['mode'],'AIR_AMBULANCE')
        self.assertLess(rows[0]['travel_hours'],2.0)

    def test_high_traffic_scenario_recalculates(self):
        normal=transport.route_scenario('Pune','Mumbai','LOW')
        heavy=transport.route_scenario('Pune','Mumbai','VERY_HIGH')
        self.assertGreaterEqual(heavy['travel_hours'],normal['travel_hours'])

if __name__=='__main__': unittest.main(verbosity=2)
