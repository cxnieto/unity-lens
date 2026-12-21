# UL003 find-per-frame: scene searches inside Update

`GameObject.Find`, `GameObject.FindWithTag`, `FindObjectOfType`, `FindFirstObjectByType` and the rest of the family search the loaded scenes. Their cost grows with the number of objects in the scene, so in `Update` they get slower as the level grows.

## Fix

Find the object once, in `Awake` or `Start`, and store the reference. Better still, assign it in the Inspector with a `[SerializeField]` field, or have the target register itself with a manager when it spawns.

```csharp
public class Follow : MonoBehaviour
{
    [SerializeField] Transform target;

    void LateUpdate() => transform.position = target.position + Vector3.back * 10f;
}
```
