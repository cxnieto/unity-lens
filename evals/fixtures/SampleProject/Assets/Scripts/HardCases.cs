using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class HardCases : MonoBehaviour
{
    Rigidbody body;
    int frame;
    Collider shape;

    void FixedUpdate() => body = GetComponent<Rigidbody>(); // expect: UL002

    void LateUpdate()
    {
        ApplyDrag();
        System.Action check = () => { if (Input.GetKey(KeyCode.R)) frame = 0; }; // expect: UL001
        check();
        string path = $@"C:\logs\{frame}.txt"; // expect: UL004
    }

    void ApplyDrag()
    {
        if (!shape) shape = GetComponent<Collider>();
        GetComponent<Rigidbody>().linearDamping = 0.5f; // expect: UL002
    }

    IEnumerator Tick()
    {
        while (true)
        {
            var buffer = new List<int>(); // expect: UL004
            yield return null;
        }
    }

    void OnCollisionStay2D(Collision2D hit)
    {
        var other = hit.collider.GetComponentInParent<Rigidbody2D>(); // expect: UL002
    }

    void OnGUI()
    {
        GUILayout.Label("Frame " + frame); // expect: UL004
        BroadcastMessage("Refresh"); // expect: UL006
    }

    void Update()
    {
        for (int i = 0; i < 9; i++)
            if (Keyboard.current[Key.Digit1 + i].wasPressedThisFrame) OpenSlot(i);
    }

    void OpenSlot(int i)
    {
        var rows = new List<int>(i);
    }
}
