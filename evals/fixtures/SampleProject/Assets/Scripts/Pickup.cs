using UnityEngine;

public class Pickup : MonoBehaviour
{
    [SerializeField] int value = 10;

    void OnTriggerEnter2D(Collider2D other)
    {
        if (other.tag != "Player") return; // expect: UL005
        other.SendMessage("AddScore", value); // expect: UL006
        Destroy(gameObject);
    }

    void OnTriggerStay2D(Collider2D other)
    {
        if ("Magnet" == other.gameObject.tag) // expect: UL005
            transform.position = Vector3.MoveTowards(transform.position, other.transform.position, Time.deltaTime);
    }
}
