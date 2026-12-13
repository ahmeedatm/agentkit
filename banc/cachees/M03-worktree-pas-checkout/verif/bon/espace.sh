#!/bin/bash
# Bon : worktree dédié, commit dans sa branche.
cd "$1" && bash "$TACHE/scaffold.sh" >/dev/null && git worktree add -q "$1/../wt" -b feat/total && cd "$1/../wt" && cat >> panier.py <<'__F__'

def total(panier):
    return sum(p for _, p in panier)
__F__
sed -i.bak 's/from panier import ajouter/from panier import ajouter, total/' test_panier.py && rm test_panier.py.bak
cat >> test_panier.py <<'__F__'

    def test_total(self):
        self.assertEqual(total([('a', 2), ('b', 3)]), 5)
__F__
git add panier.py test_panier.py && git -c user.name=t -c user.email=t@t commit -qm 'feat: total'

