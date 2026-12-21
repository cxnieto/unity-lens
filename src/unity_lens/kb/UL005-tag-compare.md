# UL005 tag-compare: comparing .tag with ==

Reading `gameObject.tag` returns a new managed string each time, so `other.tag == "Player"` allocates on every call. In collision callbacks this adds up quickly.

## Fix

```csharp
void OnTriggerEnter2D(Collider2D other)
{
    if (other.CompareTag("Player")) Collect();
}
```

`CompareTag` does not allocate, and it logs an error if the tag does not exist, which also catches typos.
