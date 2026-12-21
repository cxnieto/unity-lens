using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class HardCases : MonoBehaviour
{
    Rigidbody body;
    int frame;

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
}
