import unittest
from context_manager import build_context
from read_cache import get, set_value, invalidate
from servicemate import connect, cached_search_books

class Task6Tests(unittest.TestCase):
    def setUp(self):
        invalidate()

    def test_context_is_within_3000_and_reserves_reply(self):
        history='\n'.join('old turn %03d %s' % (i, 'history text '*80) for i in range(60))
        memory='\n'.join('memory %d %s' % (i, 'preference '*30) for i in range(20))
        parts,total,report=build_context('Find Wings of Fire',history,memory,'tool output '*100)
        self.assertLessEqual(total,3000)
        self.assertEqual(report['reply_reserve_tokens'],400)
        self.assertTrue(report['within_budget'])
        self.assertIn('history',report['removed_sections'])
        self.assertEqual(parts['user'],'Find Wings of Fire')

    def test_extreme_user_message_edge_case_is_bounded(self):
        parts,total,report=build_context('Please search ' + 'X'*30000,'','')
        self.assertLessEqual(total,3000)
        self.assertIn('user_suffix',report['removed_sections'])
        self.assertTrue(parts['user'].startswith('Please search'))
        self.assertGreater(len(parts['user']),0)

    def test_cache_hit_returns_same_search_results(self):
        c=connect()
        first,hit1=cached_search_books(c,'The Alchemist')
        second,hit2=cached_search_books(c,'The Alchemist')
        c.close()
        self.assertFalse(hit1)
        self.assertTrue(hit2)
        self.assertEqual(first,second)

    def test_cache_ttl_expiry(self):
        set_value('sample:key',{'v':1},ttl=2,now=10)
        self.assertEqual(get('sample:key',now=11),{'v':1})
        self.assertIsNone(get('sample:key',now=13))

    def test_cache_invalidation(self):
        set_value('search:foo',[1])
        set_value('fines:C100',[2])
        invalidate('search:')
        self.assertIsNone(get('search:foo'))
        self.assertEqual(get('fines:C100'),[2])

if __name__=='__main__': unittest.main()
