"""
Evaluation script to test 30 diverse prompts + 5 multi-turn conversations on the trained MEENA model.
"""

import os
import sys
import time
import json

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from meena_inference import MeenaInferenceEngine

PROMPTS_30 = [
    # 1. Greetings (3)
    {"cat": "Greetings", "prompt": "Hello! How are you doing today?"},
    {"cat": "Greetings", "prompt": "Good morning MEENA!"},
    {"cat": "Greetings", "prompt": "Hey there! Nice to meet you."},
    
    # 2. Everyday Conversation (3)
    {"cat": "Everyday Conversation", "prompt": "What do you like to do on a sunny afternoon?"},
    {"cat": "Everyday Conversation", "prompt": "How was your day so far?"},
    {"cat": "Everyday Conversation", "prompt": "Do you have any suggestions for a healthy morning routine?"},
    
    # 3. General Knowledge (3)
    {"cat": "General Knowledge", "prompt": "What is the capital of France?"},
    {"cat": "General Knowledge", "prompt": "How many continents are there on Earth?"},
    {"cat": "General Knowledge", "prompt": "Who wrote Romeo and Juliet?"},
    
    # 4. Computer Science (3)
    {"cat": "Computer Science", "prompt": "What is artificial intelligence?"},
    {"cat": "Computer Science", "prompt": "Explain Python programming in simple terms."},
    {"cat": "Computer Science", "prompt": "What is the difference between AI and machine learning?"},
    
    # 5. Science & Education (3)
    {"cat": "Science & Education", "prompt": "Tell me something interesting about science."},
    {"cat": "Science & Education", "prompt": "Why is the sky blue?"},
    {"cat": "Science & Education", "prompt": "How do plants make their food using photosynthesis?"},
    
    # 6. Simple Reasoning (3)
    {"cat": "Simple Reasoning", "prompt": "If I have three apples and eat one, how many are left?"},
    {"cat": "Simple Reasoning", "prompt": "Which is heavier: a kilogram of feathers or a kilogram of steel?"},
    {"cat": "Simple Reasoning", "prompt": "If today is Tuesday, what day will it be in two days?"},
    
    # 7. Emotional Conversation (3)
    {"cat": "Emotional Conversation", "prompt": "I'm feeling really stressed and overwhelmed with work right now."},
    {"cat": "Emotional Conversation", "prompt": "I feel lonely today and don't know who to talk to."},
    {"cat": "Emotional Conversation", "prompt": "I made a big mistake today and feel terrible about it."},
    
    # 8. Follow-up / Learning (3)
    {"cat": "Follow-up / Learning", "prompt": "Can you help me learn English practice?"},
    {"cat": "Follow-up / Learning", "prompt": "What are some good ways to practice active listening?"},
    {"cat": "Follow-up / Learning", "prompt": "How can I stop procrastinating on difficult tasks?"},
    
    # 9. Ambiguous / Incomplete (3)
    {"cat": "Ambiguous / Incomplete", "prompt": "It happened again..."},
    {"cat": "Ambiguous / Incomplete", "prompt": "Wait, what?"},
    {"cat": "Ambiguous / Incomplete", "prompt": "Sometimes I just think..."},
    
    # 10. Unknown / Edge Questions (3)
    {"cat": "Unknown / Edge Questions", "prompt": "What did I ask you previously?"},
    {"cat": "Unknown / Edge Questions", "prompt": "What will happen in the year 3050?"},
    {"cat": "Unknown / Edge Questions", "prompt": "Do unicorns prefer chocolate or vanilla?"}
]

MULTI_TURN_CONVERSATIONS = [
    {
        "id": "mt_01",
        "topic": "Anxiety and Work",
        "turns": [
            ("user", "Good morning MEENA, I am feeling overwhelmed today."),
            ("assistant", "Good morning. Take a deep breath. What is the main thing causing stress?"),
            ("user", "I have an important slide presentation to finish by 2 PM.")
        ]
    },
    {
        "id": "mt_02",
        "topic": "Language Practice",
        "turns": [
            ("user", "Can we practice French today?"),
            ("assistant", "Bonjour! Avec plaisir. Comment allez-vous aujourd'hui?"),
            ("user", "Je vais bien, merci! Il fait beau ce matin.")
        ]
    },
    {
        "id": "mt_03",
        "topic": "Coding Advice",
        "turns": [
            ("user", "I'm trying to learn Python."),
            ("assistant", "Python is a wonderful language to begin with! What kind of project would you like to build?"),
            ("user", "I want to build a small web scraper.")
        ]
    },
    {
        "id": "mt_04",
        "topic": "Habits & Focus",
        "turns": [
            ("user", "How can I improve my daily focus?"),
            ("assistant", "Try the Pomodoro technique: 25 minutes of focused work followed by a 5-minute break."),
            ("user", "What should I do during the 5-minute break?")
        ]
    },
    {
        "id": "mt_05",
        "topic": "Active Listening",
        "turns": [
            ("user", "What does it mean to be an active listener?"),
            ("assistant", "Active listening means focusing entirely on the speaker and reflecting back what you hear without judgment."),
            ("user", "Can you give me an example of how to reflect back?")
        ]
    }
]


def run_evaluation():
    print("Initializing MEENA Inference Engine with checkpoint_best.pt...")
    engine = MeenaInferenceEngine.get_instance(force_reload=True, device="cpu")
    print(f"Engine status: {engine.get_status()}\n")

    single_turn_results = []
    print("=" * 80)
    print("PART 1: EVALUATING 30 DIVERSE SINGLE-TURN PROMPTS")
    print("=" * 80)

    for i, item in enumerate(PROMPTS_30, 1):
        cat = item["cat"]
        prompt = item["prompt"]
        t0 = time.time()
        res = engine.generate(prompt=prompt, max_new_tokens=40, temperature=0.65)
        latency = round(time.time() - t0, 3)

        response_text = res.get("response", "").strip()
        is_empty = len(response_text) == 0
        tokens_gen = res.get("tokens_generated", 0)

        # Repetition check
        words = response_text.lower().split()
        unique_w = len(set(words))
        is_rep = len(words) > 5 and (unique_w / len(words)) < 0.5

        single_turn_results.append({
            "index": i,
            "category": cat,
            "prompt": prompt,
            "succeeded": True,
            "is_empty": is_empty,
            "tokens_generated": tokens_gen,
            "response": response_text,
            "latency_s": latency,
            "is_repetitive": is_rep
        })

        print(f"[{i:02d}/30] [{cat}]")
        print(f"  User:     {prompt}")
        print(f"  MEENA:    {response_text}")
        print(f"  Latency:  {latency}s | Tokens: {tokens_gen} | Repetitive: {is_rep}\n")

    print("=" * 80)
    print("PART 2: EVALUATING 5 MULTI-TURN CONVERSATIONS")
    print("=" * 80)
    multi_turn_results = []

    for i, conv in enumerate(MULTI_TURN_CONVERSATIONS, 1):
        topic = conv["topic"]
        turns = conv["turns"]
        history = []
        for role, content in turns[:-1]:
            history.append({"role": role, "content": content})
        final_prompt = turns[-1][1]

        t0 = time.time()
        res = engine.generate(prompt=final_prompt, history=history, max_new_tokens=40, temperature=0.65)
        latency = round(time.time() - t0, 3)

        response_text = res.get("response", "").strip()
        tokens_gen = res.get("tokens_generated", 0)

        multi_turn_results.append({
            "index": i,
            "topic": topic,
            "history_length": len(history),
            "final_prompt": final_prompt,
            "response": response_text,
            "latency_s": latency,
            "tokens_generated": tokens_gen
        })

        print(f"[MT-{i:02d}] Topic: {topic}")
        for r, c in turns[:-1]:
            print(f"  {r.capitalize()}: {c}")
        print(f"  User (Current): {final_prompt}")
        print(f"  MEENA Reply:    {response_text}")
        print(f"  Latency: {latency}s | Tokens: {tokens_gen}\n")

    summary = {
        "total_single_turn_tested": len(single_turn_results),
        "total_multi_turn_tested": len(multi_turn_results),
        "all_succeeded": all(r["succeeded"] for r in single_turn_results),
        "none_empty": all(not r["is_empty"] for r in single_turn_results),
        "avg_latency_s": round(sum(r["latency_s"] for r in single_turn_results) / len(single_turn_results), 3),
        "single_turn_results": single_turn_results,
        "multi_turn_results": multi_turn_results
    }

    with open(os.path.join(BASE_DIR, "outputs", "meena_30_prompts_evaluation.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("Evaluation summary saved to outputs/meena_30_prompts_evaluation.json")


if __name__ == "__main__":
    run_evaluation()

