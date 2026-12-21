using System.Collections.Generic;
using System.Linq;
using UnityEngine;

public class EnemySpawner : MonoBehaviour
{
    [SerializeField] GameObject enemyPrefab;
    readonly List<GameObject> spawned = new();

    void Start() // expect: UL007
    {
    }

    void Update()
    {
        var player = FindFirstObjectByType<PlayerController>(); // expect: UL003
        var nearby = new List<GameObject>(); // expect: UL004
        var alive = spawned.Where(e => e != null).ToList(); // expect: UL004
        if (alive.Count < 5 && player != null)
            spawned.Add(Instantiate(enemyPrefab, player.transform.position + Vector3.right * 8f, Quaternion.identity));
    }
}
