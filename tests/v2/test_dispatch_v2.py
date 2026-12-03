"""Entry wrappers must delegate once instead of shadowing their imports."""
import unittest
from unittest.mock import patch
from preference_testing.v2 import run_domain

class DispatchTests(unittest.TestCase):
    def test_movie_and_shopping_delegation(self):
        for domain in ('movies', 'shopping'):
            with self.subTest(domain=domain), patch.object(run_domain, '_run_'+domain, return_value={'status':'completed'}) as target:
                result=getattr(run_domain, 'run_'+domain)(config='unused',alias='fixture',workers=3,batch_size=7)
                self.assertEqual(result['status'],'completed')
                target.assert_called_once_with(config='unused',alias='fixture',workers=3,batch_size=7)
