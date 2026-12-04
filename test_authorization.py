"""Exercise the application handlers without a display or an account file."""

from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

import scheduler_simulation as scheduler


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.alice = " User 1 "
        self.bob = "user2"
        app = self.app = scheduler.App.__new__(scheduler.App)
        app.auth = SimpleNamespace(current_user=self.alice)
        app.jobs = {}
        app.next_id = 0
        app._ready = True
        app.result = None
        app.t = 0
        app.root = Mock()
        app.f_bold = ("Helvetica", 11, "bold")
        app.root.winfo_children.return_value = []
        app.auth.logout = lambda: setattr(app.auth, "current_user", None)
        app.show_login = Mock()
        app.user_label = Mock()
        app.tree_jobs = Mock()
        app.tree_jobs.selection.return_value = ()
        app.tree_jobs.get_children.return_value = ()
        app.job_feedback = Mock()
        app.f_arr = Mock()
        app.f_arr.get.return_value = "2"
        app.f_len = Mock()
        app.f_len.get.return_value = "5"
        app.policy = Mock(return_value="FIFO")
        app.quantum = Mock(return_value=2)
        app.desc_var = Mock()
        app.quantum_spin = Mock()
        app.pause = Mock()
        app.refresh = Mock()

    def test_add_and_other_user_denials(self):
        app = self.app
        app.on_add()
        self.assertEqual(app.jobs[0].owner, self.alice)
        app.auth.current_user = self.bob
        app.refresh_job_table()
        app.tree_jobs.insert.assert_called_with(
            "", "end", iid="0", values=("Job 0", 2, 5, self.alice, "Eligible"))
        app.tree_jobs.selection.return_value = ("0",)
        app.t = 3
        result = app.result
        app.refresh.reset_mock()
        for action in (lambda: app.on_set_held(True),
                       lambda: app.on_set_held(False), app.on_remove):
            with self.subTest(action=action):
                action()
                app.job_feedback.set.assert_called_with(
                    f"Job 0 belongs to {self.alice}. Select only your own jobs.")
                self.assertEqual(list(app.jobs), [0])
                self.assertFalse(app.jobs[0].held)
                self.assertEqual(app.t, 3)
                self.assertIs(app.result, result)
                app.refresh.assert_not_called()

    def test_remove_validates_every_target(self):
        app = self.app
        app.on_add()
        app.auth.current_user = self.bob
        app.on_add()
        for invalid_id in ("0", "99"):
            app.tree_jobs.selection.return_value = ("1", invalid_id)
            app.on_remove()
            self.assertEqual(list(app.jobs), [0, 1])
        app.tree_jobs.selection.return_value = ("1",)
        app.on_remove()
        self.assertEqual(list(app.jobs), [0])
        app.on_add()
        self.assertEqual(list(app.jobs), [0, 2])

    def test_hold_and_release_rebuild_schedule_from_zero(self):
        app = self.app
        app.on_add()
        app.tree_jobs.selection.return_value = ("0",)
        original = app.result
        app.t = 3
        app.refresh.reset_mock()
        app.on_set_held(True)
        self.assertIsNone(app.result)
        self.assertEqual(app.t, 0)
        self.assertTrue(app.jobs[0].held)
        app.refresh.assert_called_once()
        app.tree_jobs.insert.assert_called_with(
            "", "end", iid="0", values=("Job 0", 2, 5, self.alice, "Held"))
        with patch.object(scheduler.messagebox, "showinfo") as message:
            app.open_compare()
        message.assert_called_once_with(
            "Compare", "Release a held job to compare schedules.", parent=app.root)
        app.refresh.reset_mock()
        app.on_set_held(False)
        self.assertEqual(app.result, original)
        self.assertEqual(app.t, 0)
        app.refresh.assert_called_once()

    def test_signed_out_mutations_and_removed_bulk_paths(self):
        app = self.app
        app.on_add()
        app.auth.current_user = None
        app.tree_jobs.selection.return_value = ("0",)
        app.refresh.reset_mock()
        for action in (app.on_add, app.on_remove,
                       lambda: app.on_set_held(True), lambda: app.on_set_held(False)):
            action()
            app.job_feedback.set.assert_called_with("Sign in to manage jobs.")
        self.assertEqual(list(app.jobs), [0])
        self.assertFalse(app.jobs[0].held)
        self.assertEqual(app.next_id, 1)
        app.refresh.assert_not_called()
        for name in ("set_jobs", "load_preset", "on_set_lengths", "on_generate", "on_clear"):
            self.assertFalse(hasattr(app, name))

    def test_logout_and_switch_preserve_held_job(self):
        app = self.app
        app.on_add()
        app.tree_jobs.selection.return_value = ("0",)
        app.on_set_held(True)
        app.logout()
        self.assertIsNone(app.auth.current_user)
        app.show_login.assert_called_once()
        app.auth.current_user = self.bob
        app.on_set_held(False)
        self.assertEqual(app.jobs[0].owner, self.alice)
        self.assertTrue(app.jobs[0].held)
        app.on_add()
        self.assertEqual(app.jobs[1].owner, self.bob)
        self.assertEqual(app.result["ids"], [1])

    def test_compare_and_playback_use_the_same_eligible_jobs(self):
        app = self.app
        app.on_add()
        app.on_add()
        app.tree_jobs.selection.return_value = ("1",)
        app.on_set_held(True)
        jobs = [(0, 2, 5)]
        policies = list(scheduler.DISPLAY.values())
        original_simulate = scheduler.simulate
        with patch.object(scheduler, "simulate", wraps=original_simulate) as simulate:
            for policy in policies:
                app.policy.return_value = policy
                app.reset()
                self.assertEqual(app.result, original_simulate(jobs, policy, 2))
            with patch.multiple(scheduler.tk, Toplevel=Mock(), StringVar=Mock(), Canvas=Mock()):
                with patch.multiple(scheduler.ttk, Label=Mock(), Treeview=Mock(),
                                    Frame=Mock(), Combobox=Mock()):
                    app.open_compare()
            self.assertEqual(simulate.call_args_list,
                             [call(jobs, policy, 2) for policy in policies * 2])


if __name__ == "__main__":
    unittest.main()
