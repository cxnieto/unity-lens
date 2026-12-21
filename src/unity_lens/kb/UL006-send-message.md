# UL006 send-message: SendMessage and BroadcastMessage

`SendMessage`, `SendMessageUpwards` and `BroadcastMessage` find the target method by its name as a string through reflection. They are slower than a direct call, and renaming the method breaks them silently: the compiler cannot see the link.

## Fix

Call the method on a typed reference, or define an interface and look for it:

```csharp
public interface IDamageable { void TakeDamage(int amount); }

void OnCollisionEnter2D(Collision2D hit)
{
    if (hit.collider.TryGetComponent(out IDamageable target)) target.TakeDamage(10);
}
```

For one-to-many notifications, use a C# `event` or a `UnityEvent`.
