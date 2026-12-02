import unittest

from officeval_write_ownership import route


def package(targets, sources=()):
    return {"writes": list(targets), "reads": list(sources)}


class ResourceOwnershipTest(unittest.TestCase):
    def test_multiple_inputs_do_not_justify_splitting_same_target(self):
        self.assertEqual(route([package(["paper"],["reference"]),package(["paper"],["template"])]),"single")

    def test_independent_outputs_can_read_same_frozen_spec(self):
        self.assertEqual(route([package(["report"],["style"]),package(["form"],["style"])]),"by_file")

    def test_cross_package_data_dependency_is_not_parallel(self):
        writer, consumer = package(["report"]), package(["form"],["report"])
        for order in ([writer,consumer],[consumer,writer]):
            self.assertEqual(route(order),"single")

    def test_unknown_or_single_output_stays_with_controller(self):
        self.assertEqual(route([package(["paper"]),package([])]),"single")
        self.assertEqual(route([package(["paper"])]),"single")
