# UL002 getcomponent-per-frame: GetComponent inside Update

`GetComponent<T>()` searches the components attached to a GameObject. One call is cheap, but calling it in `Update`, `FixedUpdate`, `LateUpdate`, `OnGUI` or the `Stay` physics callbacks repeats the search every frame for a result that almost never changes. `GetComponents` and the `InChildren` / `InParent` variants also walk the hierarchy and can allocate an array.

## Fix

Cache the reference: look the component up once and keep it in a field.

```csharp
public class Mover : MonoBehaviour
{
    Rigidbody2D body;

    void Awake() => body = GetComponent<Rigidbody2D>();

    void FixedUpdate() => body.linearVelocity = Vector2.right;
}
```

If the component is on the same prefab, a `[SerializeField]` field assigned in the Inspector avoids the lookup entirely. `TryGetComponent` is the right call when you are checking an object you just collided with, which is a one-off lookup rather than a per-frame one.
