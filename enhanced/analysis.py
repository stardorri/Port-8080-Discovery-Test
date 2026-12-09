"""Compare snapshots and prioritize investigative leads, not attack claims."""
import heapq

def prioritize(previous, current, expected=(8080,)):
    prior = {(h,p): s for h,p,s in previous}
    queue = []
    for h,p,s in current:
        old = prior.get((h,p), 'unknown')
        score = 50*(old == 'closed_or_filtered' and s == 'open') + 20*(s == 'open' and p not in expected) + 10*(old == 'open' and s == 'closed_or_filtered')
        if score:
            heapq.heappush(queue, (-score,h,p,old,s))
    return [heapq.heappop(queue) for _ in range(len(queue))]
