# Bug classes

One class per run. Read only yours.

## L: locks and reference lifetime

Look for: a shared object used after unlock without its own reference; a missing or extra reference drop; a lock kept on an early exit; two locks taken in opposite order; a shared field accessed without its lock.

Procedure:

1. List each lock, unlock, reference gain and reference drop in the scope and its callees.
2. For each pointer read under a lock, find its last use. If that is after the unlock, name what keeps the object alive.
3. For each reference, name its owner. Follow every return, goto and label fall-through: exactly one drop or handover must happen. Check whether a failed callee has already dropped it.
4. For each shared field, list readers and writers with their threads. Look for a check under the lock and an action after it.
5. For each callee called with a lock held, check whether it takes a lock or runs a callback.

For a race, name both threads and the order.

## U: use after free, double free, use of an invalid or wrong object

Look for: memory, a mapping, a handle or a descriptor used after its end; one thing released twice; an object freed while still linked or armed; a pointer that is stale, unset or of an unexpected type.

Procedure:

1. List each release in the scope and in its callees: free, close, unmap, pool release, reference drop, buffer completion. For each, list who can still hold a pointer: requests, timers, queued work, hashes, other threads or processes.
2. For each holder, ask what exactly its reference protects: the struct only, or also what its fields point to?
3. For each stored pointer, compare the lifetime of the source with that of the holder. Include every argument of queued work.
4. For each callback that casts a void pointer, list all object kinds and all stages (not started, active, finished, reused) in which it can be called.
5. After each failed call, check what is still valid.

## M: leaks of memory, descriptors, mappings, references

Look for: a resource that no path releases; an error path that forgets one; cleanup that never runs.

Procedure:

1. List each acquisition in the scope: allocation, pool, descriptor, mapping, reference, received message data, queue or hash insert, timer.
2. For each, follow every exit, including label fall-through. Exactly one release or handover must happen.
3. For each handover, read the receiver. If it can fail, who owns the resource then? If it returns void or its result is ignored, does the caller continue as if it had worked?
4. For each object with a teardown function, list the fields and lists that can hold resources. Check that teardown empties each one, also when work is half done.
5. For each release that depends on a later event or completion, check that the event still comes after close, error or peer death.

For pool memory, say which long-lived pool grows, and what repeats the growth.

## B: bounds, arithmetic and uninitialised data

Look for: an unchecked length, offset, index or count; overflow or truncation; a signed and unsigned mix; off by one; a missing NUL; a value read before it is set.

Procedure:

1. List each value that comes from a client, an application, shared memory, a message, a file or the configuration. Follow it to each use as a size, index, offset or loop limit.
2. For each copy or write, compare the allocated size with the largest written size. Count separators, terminators, padding and escaping. A counting pass and a writing pass must use the same conditions.
3. For each calculation, write down the types. Try 0, 1, the maximum, and a negative value stored as unsigned. Check subtraction below zero.
4. For each parser loop, try empty, cut and split input.
5. For each struct not zeroed on allocation, check that every field is set before it is read.

Give one concrete input that triggers the bug.

## S: state machine and event order

Look for: a step done twice or skipped; an event in an unexpected order; a lost wakeup; a timer left armed or never armed; an operation that never ends.

Procedure:

1. List the states, flags, counters, timers and callbacks in the scope. For each, find who sets, reads and clears it, also in other files.
2. For each handler, try these events before, during and after it: timeout, peer close, error, quit, reconfiguration, a second copy of the same event.
3. For each function that can be entered again (loop, retry, nested call), compare the state at the second entry with the first. Which state is old, and which effect happens twice?
4. For each wait, name every event that ends it. Check that each error path also ends it, and that the event cannot come before registration.
5. Compare similar branches: does each update the same state? Try features together.

Name the event order and the visible result.

## E: error handling and wrong results

Look for: an ignored or misread return value; a wrong status or no answer; a lost errno; a wrong cleanup label; a crash on an unusual but accepted configuration.

Procedure:

1. List each call in the scope that can fail. Read the callee and note all its results: NXT_OK, NXT_ERROR, NXT_AGAIN, NXT_DECLINED, NXT_DONE, NULL, a partial count, or a failure only logged.
2. Compare these with the caller's test. Which result goes into the wrong branch?
3. For each error branch, check what the user, peer or waiting process receives, exactly once, and that partly changed state is restored.
4. For each goto, check that everything the label uses is set, and that the return variable holds the error.
5. For each optional configuration value, try absent, empty, zero and the largest value. Compare validation with what this code assumes.
6. Check that errno is read before another call can change it.

Name the failing call and the wrong result.
