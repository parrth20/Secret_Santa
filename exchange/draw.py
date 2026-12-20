"""The Secret Santa draw. Pure Python: no database, no Django, easy to test.

People are any hashable ids (we pass Membership ids).
An assignment is a dict {giver: receiver}.
`excluded` is a set of (giver, receiver) pairs that must not happen.

Draw = bipartite matching: givers on one side, receivers on the other,
an edge wherever the pair is allowed. Kuhn's algorithm finds a full match
whenever one exists (shuffle-and-retry can miss it).
"""
import random


class DrawImpossible(Exception):
    """No valid draw exists. `most_limited` is the person with the fewest options,
    so the organizer knows whose exclusions to relax."""

    def __init__(self, most_limited=None):
        super().__init__(f"no valid draw (most limited: {most_limited})")
        self.most_limited = most_limited


def find_match(givers, receivers, allowed, rng):
    """Match every giver to a different receiver. Returns {giver: receiver} or None.

    Kuhn's augmenting paths: for each giver, take a free receiver, or move the
    receiver's current giver to another receiver to make room.
    Shuffling the order makes the result random.
    """
    receivers = list(receivers)
    rng.shuffle(receivers)
    givers = list(givers)
    rng.shuffle(givers)
    options = {g: [r for r in receivers if allowed(g, r)] for g in givers}
    giver_of = {}  # receiver -> giver

    # ponytail: recursive, depth <= group size; fine below ~900 people per group.
    def place(giver, seen):
        for r in options[giver]:
            if r in seen:
                continue
            seen.add(r)
            if r not in giver_of or place(giver_of[r], seen):
                giver_of[r] = giver
                return True
        return False

    for g in givers:
        if not place(g, set()):
            return None
    return {g: r for r, g in giver_of.items()}


def draw(people, excluded=frozenset(), rng=random):
    """Full draw for a group. Raises DrawImpossible if no valid draw exists."""
    people = list(people)

    def allowed(g, r):
        return g != r and (g, r) not in excluded

    match = find_match(people, people, allowed, rng) if len(people) >= 2 else None
    if match is None:
        options = {p: sum(allowed(p, r) for r in people) for p in people}
        raise DrawImpossible(min(options, key=options.get) if options else None)
    return match


def remove_dropout(assignments, dropout, excluded=frozenset(), rng=random):
    """Return a new assignment without `dropout`, changing as few people as possible.

    Before: G -> dropout -> R. G lost a receiver, R lost a giver.
    Re-match G plus a few random helpers to {R + the helpers' receivers},
    never giving a helper their old receiver. So G can't tell whether their
    new person was the dropout's, and everyone else keeps their assignment.
    If that fails, try more helpers, and finally a full redraw.
    """
    G = next(g for g, r in assignments.items() if r == dropout)
    R = assignments[dropout]
    kept = {g: r for g, r in assignments.items() if g not in (dropout, G)}
    others = list(kept)

    size = 2
    while others and size <= 2 * len(others):
        helpers = rng.sample(others, min(size, len(others)))
        givers = [G] + helpers
        receivers = [R] + [kept[h] for h in helpers]

        def allowed(g, r):
            old = kept.get(g)
            return g != r and r != old and (g, r) not in excluded

        match = find_match(givers, receivers, allowed, rng)
        if match:
            return {**kept, **match}
        size *= 2

    # Local repair impossible (tiny group or tight exclusions): redraw everyone left.
    return draw([p for p in assignments if p != dropout], excluded, rng)
