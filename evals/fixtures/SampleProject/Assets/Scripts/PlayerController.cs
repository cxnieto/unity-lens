using UnityEngine;

public class PlayerController : MonoBehaviour
{
    [SerializeField] float speed = 5f;
    [SerializeField] TMPro.TMP_Text speedLabel;

    void Update()
    {
        float x = Input.GetAxis("Horizontal"); // expect: UL001
        if (Input.GetKeyDown(KeyCode.Space)) Jump(); // expect: UL001
        var body = GetComponent<Rigidbody2D>(); // expect: UL002
        body.linearVelocity = new Vector2(x * speed, body.linearVelocity.y);
        speedLabel.text = $"Speed: {body.linearVelocity.magnitude:0.0}"; // expect: UL004
        Debug.Log("moving"); // expect: UL008
    }

    void Jump() { }
}
