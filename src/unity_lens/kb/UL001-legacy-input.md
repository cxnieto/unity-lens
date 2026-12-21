# UL001 legacy-input: UnityEngine.Input with the new Input System

Unity's Player Settings has an option called **Active Input Handling** with three values: the old Input Manager, the new Input System package, or both. It is stored in `ProjectSettings/ProjectSettings.asset` as `activeInputHandler` (0 = old, 1 = new, 2 = both).

When only the new Input System is active, calls to `UnityEngine.Input` (`Input.GetKey`, `Input.GetAxis`, `Input.mousePosition` and the rest) throw an `InvalidOperationException` at runtime. The script compiles fine and fails only when the line runs, so it is easy to miss.

## Fix

Read input through the `UnityEngine.InputSystem` namespace:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

public class Jumper : MonoBehaviour
{
    [SerializeField] InputActionReference jump;

    void OnEnable() => jump.action.Enable();
    void OnDisable() => jump.action.Disable();

    void Update()
    {
        if (jump.action.WasPressedThisFrame()) Jump();
    }

    void Jump() { }
}
```

For quick prototypes, `Keyboard.current.spaceKey.wasPressedThisFrame` and `Mouse.current.position.ReadValue()` replace the old static calls.

When the setting is **Both**, the old calls still work, but each one is a blocker for switching the project to the new system only.
