using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;

public class CleanMover : MonoBehaviour
{
    [SerializeField] PlayerInput playerInput;
    Rigidbody2D body;
    readonly List<Collider2D> hits = new();
    string hint = "Press Input.GetKey(Space) to jump";

    void Awake()
    {
        body = GetComponent<Rigidbody2D>();
        var points = new List<Vector3>();
        Debug.Log("ready");
    }

    void Start()
    {
        var ordered = FindObjectsByType<Transform>(FindObjectsSortMode.None).Where(t => t.CompareTag("Waypoint")).ToArray();
        Debug.Log(ordered.Length);
    }

    void Update()
    {
        // Old code: float x = Input.GetAxis("Horizontal"); GetComponent<Rigidbody2D>();
        /* GameObject.Find("Player") used to live here */
        Vector2 move = playerInput.actions["Move"].ReadValue<Vector2>();
        body.linearVelocity = new Vector2(move.x * 5f, body.linearVelocity.y);
        hits.Clear();
        if (Keyboard.current.escapeKey.wasPressedThisFrame) enabled = false;
        if (Keyboard.current.spaceKey.wasPressedThisFrame) Shoot();
        if (Keyboard.current.fKey.wasPressedThisFrame)
        {
            Reload();
        }
    }

    void Shoot()
    {
        var projectile = Instantiate(body.gameObject).GetComponent<Rigidbody2D>();
        projectile.linearVelocity = Vector2.right * 10f;
    }

    void Reload()
    {
        var ammo = FindFirstObjectByType<CleanMover>();
        Debug.Log("reloaded");
    }

    void OnTriggerEnter2D(Collider2D other)
    {
        if (other.CompareTag("Player")) UpdateScore(other);
    }

    void UpdateScore(Collider2D other)
    {
        var score = other.GetComponent<Collider2D>();
        Debug.Log($"scored {score.name}");
    }
}
