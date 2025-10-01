import inference
import os
import subprocess
from threading import Timer
from pathlib import Path
import sys
import importlib
import re

model = inference.resolve_model(None)
problem_description_nl = ""
possible_actions = ""

class State:
    """
    Represents a state node in the search graph with its associated metadata.

    Each state tracks its position in the search graph, action history,
    diagram information, and verification status.
    """
    def __init__(self, parent, id, action_path, action_taken, state_nl=None, reasoning=None,
                 diagram_schema=None, diagram_code=None, diagram_picture=None):
        self.parent = parent
        self.id = id
        self.action_path = action_path
        self.action_taken = action_taken
        self.action_reasoning_nl = reasoning
        self.state_nl = state_nl
        self.child_states = []
        self.diagram_schema = diagram_schema
        self.diagram_code = diagram_code
        self.diagram_picture = diagram_picture
        self.active = True
        self.depth = parent.depth + 1 if parent else 0
        self.cost = 0
        self.action_path_reasoning = {}
        self.count_added_to_backtrack = 0


def ini_g_diagrams(problem_name, problem_dir, problem_description, initial_state, goal_state, model, goal=False, params=None, error_message=None):
    """
    Generates diagrams for initial or goal states of the problem.

    Attempts to create a valid diagram schema and code for the specified state,
    with multiple retry attempts if needed.
    """
    if params is None:
        params = {}
    domain_name = problem_name.split("_instance")[0]
    diagram_temp = params.get('Diag_initial_temp', 0.0)
    attempts = 0
    max_diag_attempts = params.get('max_diag_attempts', 10)
    Diag_temp_incr = params.get('Diag_temp_incr', 0.1)
    state = goal_state if goal else initial_state
    print(f"getting diagram of {'goal' if goal else 'initial'} state")
    fallback_diagram_schema = None
    fallback_diagram_code = None
    fallback_diagram_picture = None
    not_pass_tests = False
    previous_attempt = None

    # Generate diagram schema
    while attempts < max_diag_attempts:
        try:
            diagram_schema = inference.generate_diagram_schema_ini_g(
                problem_description, initial_state, goal_state, model, diagram_temp, domain_name, goal, previous_attempt, error_message
            )
            if fallback_diagram_schema is None:
                fallback_diagram_schema = diagram_schema
            state.diagram_schema = diagram_schema

            validity, error_message = inference.test_diagram_schema_ini_g(
                problem_description, initial_state, goal_state, model, goal
            )
            if validity:
                break
            else:
                record_diagram_attempt(problem_dir, error_message, state, attempts + 1)
                diagram_temp += Diag_temp_incr
                previous_attempt = diagram_schema
        except Exception as e:
            error_message = str(e)
            record_diagram_attempt(problem_dir, error_message, state, attempts + 1)
            diagram_temp += Diag_temp_incr
            previous_attempt = diagram_schema
        attempts += 1

    if attempts >= max_diag_attempts and fallback_diagram_schema is not None:
        state.diagram_schema = fallback_diagram_schema
        not_pass_tests = True
    elif attempts >= max_diag_attempts:
        raise ValueError("Ran out of max attempts when generating diagram schema")

    # Generate diagram code & picture
    attempts = 0
    diagram_temp = params.get('Diag_initial_temp', 0.0)
    previous_attempt = None
    error_message = None
    while attempts < max_diag_attempts:
        try:
            save_path = f"{problem_dir}/state_{state.id}/attempts/diagram_attempts/diagram_attempt_{attempts + 1}.png"
            diagram_code = inference.generate_diagram_code_ini_g(
                domain_name, problem_description, initial_state, goal_state, model,
                diagram_temp, save_path, goal, previous_attempt, error_message
            )
            if fallback_diagram_code is None:
                fallback_diagram_code = diagram_code
                fallback_diagram_picture = save_path
            state.diagram_code = diagram_code

            error = execute_diagram_code(problem_dir, diagram_code, state.id, attempts + 1, save_path)
            state.diagram_picture = save_path
            if not error:
                validity, error_message = inference.test_diagram_ini_g(
                    problem_description, initial_state, goal_state, domain_name, model, goal
                )
                if validity:
                    break
                else:
                    record_diagram_attempt(problem_dir, error_message, state, attempts + 1)
                    diagram_temp += Diag_temp_incr
                    previous_attempt = diagram_code
            else:
                record_diagram_attempt(problem_dir, error_message, state, attempts + 1)
                diagram_temp += Diag_temp_incr
                previous_attempt = diagram_code
        except Exception as e:
            error_message = str(e)
            record_diagram_attempt(problem_dir, error_message, state, attempts + 1)
            diagram_temp += Diag_temp_incr
            previous_attempt = diagram_code
        attempts += 1

    if attempts >= max_diag_attempts and fallback_diagram_code is not None:
        state.diagram_code = fallback_diagram_code
        state.diagram_picture = fallback_diagram_picture
        not_pass_tests = True
    elif attempts >= max_diag_attempts:
        raise ValueError("Ran out of max attempts when generating diagram")

    store_diagram(problem_dir, state, not_pass_tests)
    return not_pass_tests


def setup(problem_name, problem_dir, params):
    """
    Initialize the problem by loading problem description, initial/goal states,
    and generating their diagrams.

    Returns the initial state, goal state, problem description, and possible actions.
    """
    if not os.path.exists(problem_dir):
        os.makedirs(problem_dir, exist_ok=True)

    # Read the problem description, initial state, and goal state from files
    with open(f"{problem_dir}/problem_description.txt", 'r') as file:
        problem_description_nl = file.read()
    with open(f"{problem_dir}/initial_state.txt", 'r') as file:
        initial_state_nl = file.read()
    with open(f"{problem_dir}/goal_state.txt", 'r') as file:
        goal_state_nl = file.read()
    with open(f"{problem_dir}/possible_actions.txt", 'r') as file:
        possible_actions = file.read()

    initial_state = State(
        parent=None,
        id=0,
        action_path=[],
        action_taken=None,
        state_nl=initial_state_nl
    )
    goal_state = State(
        parent=None,
        id=9999,
        action_path=[],
        action_taken=None,
        state_nl=goal_state_nl
    )

    ini_g_diagrams(problem_name, problem_dir, problem_description_nl, initial_state, goal_state, model, False, params)
    ini_g_diagrams(problem_name, problem_dir, problem_description_nl, initial_state, goal_state, model, True, params)

    return initial_state, goal_state, problem_description_nl, possible_actions


def setup_child_state(problem_dir, child_state_id):
    """
    Create directory structure for a new child state.
    """
    state_dir = f"{problem_dir}/state_{child_state_id}"
    os.makedirs(state_dir, exist_ok=True)
    attempts = os.path.join(state_dir, "attempts")
    os.makedirs(attempts, exist_ok=True)
    child_attempts = os.path.join(attempts, "child_attempts")
    os.makedirs(child_attempts, exist_ok=True)
    diagram_attempts = os.path.join(attempts, "diagram_attempts")
    os.makedirs(diagram_attempts, exist_ok=True)


def record_state_ranking(problem_dir, ranked_states, depth, reasoning):
    """
    Record state ranking information to a file for the given depth.
    """
    ranking_dir = f"{problem_dir}/ranking"
    if not os.path.exists(ranking_dir):
        os.makedirs(ranking_dir, exist_ok=True)
    ranking_file = f"{ranking_dir}/depth_{depth}_ranking.txt"
    with open(ranking_file, 'w') as file:
        file.write(f"Ranking at depth {depth}\n")
        file.write(f"Model's reasoning and response:\n{reasoning}\n")
        file.write("\nFinal ranking:\n")
        for idx, state in enumerate(ranked_states):
            file.write(f"Rank {idx + 1}: State ID {state.id}\n")
            file.write(f"State Description: {state.state_nl}\n")
            file.write("\n")


def beam_search(problem_name, problem_dir, pddl_module, k, params):
    """
    Perform beam search to find a path from initial state to goal state.

    Uses beam width k to limit the number of states expanded at each depth.
    Includes backtracking when all states at a depth fail verification.

    Returns True if goal found, False otherwise.
    """
    global possible_actions
    global problem_description_nl

    initial_state, goal_state, problem_description_nl, possible_actions = setup(problem_name, problem_dir, params)
    initial_state.depth = 0
    initial_state.active = True
    open_list = [initial_state]
    last_id = 0
    depth = 0
    domain_name = problem_name.split("_instance")[0]

    # Dictionary to store last valid nodes, key is depth, value is list of nodes
    last_valid_nodes = {}

    while open_list or last_valid_nodes:
        if depth > params["max_depth"]:
            print("Max depth reached. Restarting")
            return False

        print(f"Expanding nodes at depth {depth}")
        next_depth_states = []

        # Expand all active nodes at current depth
        for current_state in open_list:
            if not current_state.active:
                continue

            goal_reached = inference.check_goal_state(problem_description_nl, current_state, goal_state, initial_state, model)
            if goal_reached:
                print("Found goal!!")
                print(current_state.action_path)
                record_goal_state(problem_dir, current_state)
                pddl_plan = pddl_module.path_to_pddl_format(current_state.action_path, domain_name, problem_name, model)
                plan_pddl_path = os.path.join(problem_dir, 'plan.pddl')
                with open(plan_pddl_path, 'w') as f:
                    f.write(pddl_plan)
                return True

            if last_id < params['max_id']:
                print(f"Expanding state {current_state.id}")
                children, last_id = generate_child_states(problem_dir, initial_state, current_state, last_id, goal_state, params, problem_name)
                record_child_states(problem_dir, current_state, children)
                next_depth_states.extend(children)
            else:
                print("Generated max number of children! max_id limit reached.")
                return False

        # Now do the ranking if we have more valid states than beam width
        num_nodes_at_next_depth = len([s for s in next_depth_states if s.active])
        if num_nodes_at_next_depth > k:
            print(f"Number of valid nodes at depth {depth + 1} ({num_nodes_at_next_depth}) exceeds beam width ({k}) -> ranking...")
            ranked_states, reasoning = inference.rank_states(
                next_depth_states, problem_description_nl, goal_state, model
            )
            for idx, node in enumerate(ranked_states):
                if idx < k:
                    node.active = True
                else:
                    node.active = False
                    update_info_file_inactive(problem_dir, node, "INACTIVE REASON: Pruned in beam search")
            record_state_ranking(problem_dir, ranked_states, depth + 1, reasoning)
            next_depth_states = ranked_states[:k]
        else:
            print(f"Number of valid nodes at depth {depth + 1} ({num_nodes_at_next_depth}) "
                  f"≤ beam width ({k}), skipping ranking/pruning.")

        open_list = next_depth_states

        # Add the actions that passed all of the checks to the last_valid_nodes
        for state in next_depth_states:
            if state.count_added_to_backtrack < params["state_backtracking_limit"]:
                state.count_added_to_backtrack += 1
                node_depth = state.depth
                if node_depth not in last_valid_nodes:
                    last_valid_nodes[node_depth] = []
                if state not in last_valid_nodes[node_depth]:
                    last_valid_nodes[node_depth].append(state)

        if not open_list and last_valid_nodes:
            max_depth = max(last_valid_nodes.keys())
            print(f"No nodes in open_list, resuming search from last valid nodes at depth {max_depth}")
            for st in last_valid_nodes[max_depth]:
                st.count_added_to_backtrack += 1
            if last_valid_nodes[max_depth][0].count_added_to_backtrack <= params["state_backtracking_limit"]:
                open_list = last_valid_nodes[max_depth]
            else:
                open_list = last_valid_nodes.pop(max_depth)
            depth = max_depth
            for s in open_list:
                s.child_states = []
                s.active = True
        else:
            depth += 1

    print("Search completed without finding a goal state.")
    return False


def record_child_states(problem_dir, current_state, child_states):
    """
    Record child states information to a file for the given parent state.
    """
    child_states_dir = f"{problem_dir}/state_{current_state.id}"
    os.makedirs(child_states_dir, exist_ok=True)
    child_states_file_path = f"{child_states_dir}/child_states.txt"
    with open(child_states_file_path, 'w') as file:
        file.write(f"Current State ID: {current_state.id}\n")
        file.write(f"Current State Description: {current_state.state_nl}\n")
        file.write("\n")
        for child in child_states:
            file.write(f"Child State ID: {child.id}\n")
            file.write(f"Action Taken: {child.action_taken}\n")
            file.write(f"State Description: {child.state_nl}\n")
            file.write("\n")


def record_goal_state(problem_dir, state):
    """
    Record goal state information and path from initial state to goal.
    Copies diagrams of intermediate states into the goal state directory.
    """
    state_dir = f"{problem_dir}/goal_state"
    if not os.path.exists(state_dir):
        os.makedirs(state_dir, exist_ok=True)

    # Reconstruct the path from the initial state to the goal state
    path = []
    current = state
    while current is not None:
        path.append(current)
        current = current.parent
    path.reverse()

    # Write the goal state properties to the file
    file_path = os.path.join(state_dir, "found_goal_state_information.txt")
    with open(file_path, 'w') as file:
        file.write(f"State ID: {state.id}\n")
        file.write(f"Action Path: {state.action_path}\n")
        file.write(f"Action Taken: {state.action_taken}\n")
        file.write(f"State Description: {state.state_nl}\n")
        file.write(f"Action Reasoning: {state.action_reasoning_nl}\n")
        file.write(f"diagram schema: {state.diagram_schema}\n")
        file.write(f"Diagram Code: {state.diagram_code}\n")
        file.write(f"Diagram Picture Path: {state.diagram_picture}\n")
        file.write(f"Cost: {state.cost}\n")
        file.write("\n")

    # Copy the diagrams of the intermediate states into the goal state directory
    for idx, s in enumerate(path):
        if s.diagram_picture and os.path.exists(s.diagram_picture):
            diagram_path = f"{state_dir}/diagram_state_{s.id}.png"
            from_path = f"{problem_dir}/state_{s.id}/diagram.png"
            os.system(f"cp {from_path} {diagram_path}")

    print(f"Goal state and path diagrams recorded in {state_dir}")


def record_child_attempt(problem_dir, error_message, action_reasoning, new_state_nl, action_taken, nth_attempt, current_state):
    """
    Record information about a failed child state generation attempt.
    """
    child_attempts_dir = f"{problem_dir}/state_{current_state.id}/attempts/child_attempts"
    if not os.path.exists(child_attempts_dir):
        os.makedirs(child_attempts_dir, exist_ok=True)

    attempt_file_path = os.path.join(child_attempts_dir, f"child_attempt_{nth_attempt}.txt")
    with open(attempt_file_path, 'w') as file:
        file.write(f"Attempt Number: {nth_attempt}\n")
        file.write(f"Error Message: {error_message}\n\n")
        file.write("Action Reasoning:\n")
        file.write(f"{action_reasoning}\n\n")
        file.write("New State Description:\n")
        file.write(f"{new_state_nl}\n\n")
        file.write("Action Chosen:\n")
        file.write(f"{action_taken}\n")


def generate_child_states(problem_dir, initial_state, current_state, last_id, goal_state, params, problem_name):
    """
    Generate valid child states from a current state.

    Attempts to create unique, valid child states by taking different actions.
    Verifies each child state through diagram generation and action path validation.

    Returns list of valid child states and the updated last_id.
    """
    child_temp = params['child_initial_temp']
    num_children = 0
    attempts = 0
    max_child_attempts = params['max_child_attempts']
    branching_factor = params['max_child_attempts']
    child_temp_incr = params['child_temp_incr']
    max_child_temp = params['max_child_temp']
    previous_attempt = None
    error_message = None

    while num_children < branching_factor and attempts < max_child_attempts:
        try:
            if child_temp > max_child_temp:
                child_temp = max_child_temp

            chosen_actions = []
            for child in current_state.child_states:
                if child.active == True:
                    chosen_actions.append(child.action_taken)

            attempts += 1
            print(f"attempt number {attempts} for getting child states (temp = {child_temp})")
            action_reasoning, new_state_nl, action_taken = inference.next_action(
                problem_description_nl, possible_actions, initial_state, current_state, goal_state, model,
                child_temp, chosen_actions, previous_attempt, error_message
            )
            if action_taken == "":
                continue

            is_unique = inference.is_unique_action(
                problem_description_nl, current_state, action_taken, new_state_nl, model
            )

            if (not current_state.child_states) or is_unique:
                last_id += 1
                new_child = State(
                    id=last_id,
                    parent=current_state,
                    action_path=current_state.action_path + [action_taken],
                    action_taken=action_taken,
                    reasoning=action_reasoning,
                    state_nl=new_state_nl
                )
                new_child.action_path_reasoning = dict(current_state.action_path_reasoning)
                new_child.action_path_reasoning[f"action {len(current_state.action_path)}:" + action_taken] = action_reasoning
                new_child.depth = current_state.depth + 1
                new_child.cost = current_state.cost + 1

                setup_child_state(problem_dir, new_child.id)
                create_info_file(problem_dir, new_child, params)
                print(f"created the {num_children+1}th child state (temp = {child_temp})")

                previous_attempt = None
                error_message = None

                not_pass_test, error_message_action = generate_diagrams(problem_name.split("_instance")[0], problem_dir, problem_description_nl, new_child, initial_state, model, params, goal_state)

                if not_pass_test:
                    print(f"Child state {new_child.id} is invalid: {error_message_action}")
                    new_child.active = False
                    update_info_file_inactive(problem_dir, new_child, f"INACTIVE REASON: deactivated because diagram generation failed or invalid action chosen: {error_message_action}", None)
                    previous_attempt = new_child.action_taken
                    error_message = error_message_action
                else:
                    is_valid_path, reasoning = inference.check_action_path(
                        problem_description_nl,
                        initial_state,
                        new_child,
                        goal_state,
                        new_child.action_path,
                        possible_actions,
                        model
                    )

                    if not is_valid_path:
                        print(f"State {new_child.id} failed the action path verification test: {reasoning}")
                        new_child.active = False
                        update_info_file_inactive(problem_dir, new_child, f"INACTIVE REASON: action path invalid: {reasoning}")
                    else:
                        print(f"successfully verified the action of new state {new_child.id} with the path: {reasoning}")
                        update_info_file_inactive(problem_dir, new_child, f"successfully verified the action of new state {new_child.id} with the path: {reasoning}")
                        current_state.child_states.append(new_child)
                        num_children += 1
            else:
                error_message = "Action not unique compared to other actions chosen from this state before. Choose a new action"
                print("new action not unique")
                record_child_attempt(problem_dir, error_message, action_reasoning, new_state_nl, action_taken, attempts, current_state)
                previous_attempt = action_taken
        except Exception as e:
            print(e)
            record_child_attempt(problem_dir, error_message, action_reasoning, new_state_nl, action_taken, attempts, current_state)

        child_temp += child_temp_incr

    return current_state.child_states, last_id


def record_diagram_attempt(problem_dir, error_message, state, nth_attempt):
    """
    Record information about a failed diagram generation attempt.
    """
    diagram_attempts_dir = f"{problem_dir}/state_{state.id}/attempts/diagram_attempts"
    if not os.path.exists(diagram_attempts_dir):
        os.makedirs(diagram_attempts_dir, exist_ok=True)
    attempt_file_path = os.path.join(diagram_attempts_dir, f"diagram_attempt_{nth_attempt}.txt")
    with open(attempt_file_path, 'w') as file:
        file.write(f"Attempt Number: {nth_attempt}\n")
        file.write(f"Error Message: {error_message}\n\n")
        file.write("diagram schema:\n")
        file.write(f"{state.diagram_schema}\n\n")
        file.write("Diagram Code:\n")
        file.write(f"{state.diagram_code}\n")


def generate_diagrams(domain_name, problem_dir, problem_description, child_state, initial_state, model, params, goal_state):
    """
    Generate diagram schema and code for a child state.

    Uses a two-step process: first generating and validating the diagram schema,
    then generating and executing the diagram code. Multiple retry attempts
    are made for each step if needed.

    Returns whether tests were passed and any error message.
    """
    max_attempts = params['max_diag_attempts']

    print(f"Getting diagram of state {child_state.id}")

    not_pass_tests = False

    previous_encoding = None
    previous_code = None
    error_message_encoding = None
    error_message_action = None
    step = "encoding"

    attempts = 0
    while attempts < max_attempts or child_state.diagram_picture == None:
        if step == "encoding" and attempts < max_attempts:
            try:
                print(f"[Attempt {attempts+1}] Generating diagram schema")
                diagram_schema = inference.generate_diagram_schema(
                    problem_description,
                    initial_state,
                    child_state,
                    model,
                    0.0,
                    previous_encoding,
                    error_message_encoding
                )

                attempts += 1

                # Test the encoding
                child_state.diagram_schema = diagram_schema
                validity, error_message_encoding = inference.test_diagram_schema(
                    problem_description, initial_state, child_state, model
                )

                if not validity:
                    print(f"Encoding invalid: {error_message_encoding}")
                    record_diagram_attempt(problem_dir, error_message_encoding, child_state, attempts+1)
                    previous_encoding = diagram_schema
                    continue
                else:
                    print("diagram schema is valid.")
                    previous_encoding = None
                    error_message_encoding = None
                    step = "code"
            except Exception as e_enc:
                print(f"Exception in encoding step: {error_message_encoding}")
                record_diagram_attempt(problem_dir, error_message_encoding, child_state, attempts+1)
                continue
        else:
            try:
                print(f"[Attempt {attempts+1}] Generating diagram code")
                save_path = f"{problem_dir}/state_{child_state.id}/attempts/diagram_attempts/diagram_attempt_{attempts+1}.png"

                diagram_code = inference.generate_diagram_code(
                    domain_name,
                    problem_description,
                    child_state,
                    initial_state,
                    model,
                    0.0,
                    save_path,
                    previous_code,
                    error_message_action
                )
                attempts += 1

                child_state.diagram_code = diagram_code

                error_exec = execute_diagram_code(problem_dir, diagram_code, child_state.id, attempts+1, save_path)

                if error_exec:
                    error_message_action = f"Code execution failed: {error_exec}"
                    print(error_message_action)
                    record_diagram_attempt(problem_dir, error_message_action, child_state, attempts+1)
                    previous_code = diagram_code
                    continue

                child_state.diagram_picture = save_path

                validity_action, error_message_action = inference.check_action_validity(
                    problem_description_nl,
                    child_state.parent,
                    child_state.action_taken,
                    child_state.state_nl,
                    child_state.action_reasoning_nl,
                    child_state,
                    goal_state,
                    possible_actions,
                    initial_state,
                    model
                )

                if not validity_action:
                    print(f"Diagram test failed: {error_message_action}")
                    record_diagram_attempt(problem_dir, error_message_action, child_state, attempts+1)
                else:
                    print(f"Successfully generated & tested diagram for state {child_state.id}")
                    error_message_action = None
                break

            except Exception as e_code:
                error_message = str(e_code)
                print(f"Exception in code step: {error_message}")
                record_diagram_attempt(problem_dir, error_message_action, child_state, attempts+1)
                continue

    if attempts >= max_attempts or error_message_action != None:
        print("Reached maximum attempts without a fully valid diagram.")
        not_pass_tests = True

    store_diagram(problem_dir, child_state, not_pass_tests)
    return not_pass_tests, error_message_action


def execute_diagram_code(problem_dir, diagram_code, child_state_id, nth_attempt, save_path):
    """
    Execute the generated diagram code to create the visualization.

    Handles timeouts and execution errors. Returns any error message or None if successful.
    """
    diagram_attempts_dir = f"{problem_dir}/state_{child_state_id}/attempts/diagram_attempts"
    os.makedirs(diagram_attempts_dir, exist_ok=True)

    diagram_code = re.sub(r'plt\.show\(\)', '', diagram_code)
    if 'plt.savefig' in diagram_code and 'plt.close' not in diagram_code:
        diagram_code += '\nimport matplotlib.pyplot as plt\nplt.close()'

    diagram_code_path = os.path.join(diagram_attempts_dir, f"diagram_code_{nth_attempt}.py")
    with open(diagram_code_path, 'w') as file:
        file.write(diagram_code)

    cmd = ['python', diagram_code_path]
    ping = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    cancelled = False

    def kill(process):
        process.kill()

    my_timer = Timer(10, kill, [ping])
    try:
        my_timer.start()
        stdout, stderr = ping.communicate()
    finally:
        my_timer.cancel()

    if stderr.decode('ascii'):
        cancelled = True

    if cancelled:
        file_path = Path(save_path)
        if file_path.is_file() and file_path.stat().st_size == 0:
            return "Execution timed out"
        elif stderr:
            return stderr.decode('ascii')
    return None


def store_diagram(problem_dir, child_state, not_pass_tests):
    """
    Store the generated diagram picture, code, and schema for a state.
    Records if the diagram did not pass tests but was stored as a fallback.
    """
    state_dir = f"{problem_dir}/state_{child_state.id}"
    if not os.path.exists(state_dir):
        os.makedirs(state_dir, exist_ok=True)

    # Store the diagram picture
    if child_state.diagram_picture and os.path.exists(child_state.diagram_picture):
        diagram_path = os.path.join(state_dir, "diagram.png")
        os.rename(child_state.diagram_picture, diagram_path)
        child_state.diagram_picture = diagram_path

    # Store the diagram code
    if child_state.diagram_code:
        diagram_code_path = os.path.join(state_dir, "diagram_code.py")
        with open(diagram_code_path, 'w') as file:
            file.write(child_state.diagram_code)

    # Store the diagram schema
    if child_state.diagram_schema:
        diagram_schema_path = os.path.join(state_dir, "diagram_schema.txt")
        with open(diagram_schema_path, 'w') as file:
            file.write(child_state.diagram_schema)

    # Record if the diagram did not pass the test but was stored due to max attempts
    if not_pass_tests:
        with open(os.path.join(state_dir, "diagram_status.txt"), 'w') as file:
            file.write("This diagram did not pass the test but was stored due to running out of attempts.\n")


def get_last_valid_node(current_state, invalid_action_index):
    """
    Find the last valid node in the path based on the invalid action index.
    """
    if invalid_action_index is None:
        return None
    steps_to_go_back = invalid_action_index + 1
    last_valid_node = current_state
    for _ in range(steps_to_go_back):
        if last_valid_node.parent:
            last_valid_node = last_valid_node.parent
        else:
            return None
    return last_valid_node


def move_nodes_to_tries(problem_dir):
    """
    Move all state folders into a 'tries' folder for archiving.
    """
    import shutil
    tries_dir = os.path.join(problem_dir, 'tries')
    if os.path.exists(tries_dir):
        shutil.rmtree(tries_dir)
    os.makedirs(tries_dir, exist_ok=True)

    for item in os.listdir(problem_dir):
        item_path = os.path.join(problem_dir, item)
        if os.path.isdir(item_path):
            if item.startswith('state_'):
                shutil.move(item_path, tries_dir)


def reset_problem_directory(problem_dir):
    """
    Remove all state folders and search-related files from the problem directory.
    """
    import shutil
    for item in os.listdir(problem_dir):
        item_path = os.path.join(problem_dir, item)
        if os.path.isdir(item_path):
            if item.startswith('state_'):
                shutil.rmtree(item_path)

    ranking_dir = os.path.join(problem_dir, 'ranking')
    if os.path.exists(ranking_dir):
        shutil.rmtree(ranking_dir)


def create_info_file(problem_dir, state, params):
    """
    Create an information file for a state recording its properties.
    """
    info_file_path = f"{problem_dir}/state_{state.id}/info.txt"
    with open(info_file_path, 'w') as f:
        parent_id = state.parent.id if state.parent else None
        f.write(f"Parent State ID: {parent_id}\n")
        f.write(f"State Depth: {state.depth}\n")
        f.write(f"Action Taken: {state.action_taken}\n")
        f.write(f"Action Reasoning: {state.action_reasoning_nl}\n")
        f.write(f"State Description: {state.state_nl}\n")
        f.write(f"Action Path: {state.action_path}\n")


def update_info_file_inactive(problem_dir, state, reason, invalid_action_idx=None):
    """
    Update a state's info file with inactivation reason.
    """
    info_file_path = f"{problem_dir}/state_{state.id}/info.txt"
    if os.path.exists(info_file_path):
        with open(info_file_path, 'a') as f:
            f.write(f"\n{reason}\n")


def main():
    """
    Main entry point for the search algorithm.

    Parses command line arguments, sets up parameters, and runs beam search.
    """
    if len(sys.argv) < 3:
        print("Usage: python search.py <problem_name> <problem_dir> "
              "[--child_initial_temp=FLOAT] [--beam_width=INT] [--max_child_attempts=INT] ...")
        sys.exit(1)

    problem_name = sys.argv[1]
    problem_dir = sys.argv[2]

    # Default parameters
    params = {
        'child_initial_temp': 0.5,
        'beam_width': 4,
        'max_child_attempts': 4,
        'child_temp_incr': 0.4,
        'max_child_temp': 1.2,
        'max_diag_attempts': 4,
        'max_id': 120,
        'max_depth': 28,
        "state_backtracking_limit": 2,
    }

    optional_args = sys.argv[3:]
    model_arg = None
    filtered_args = []
    for arg in optional_args:
        if arg.startswith('--model='):
            model_arg = arg.split('=', 1)[1]
        else:
            filtered_args.append(arg)
    optional_args = filtered_args

    global model
    model = inference.resolve_model(model_arg)
    os.environ["VT_MODEL"] = model

    def parse_value(key, val_str):
        default_val = params[key]
        if isinstance(default_val, int):
            return int(val_str)
        elif isinstance(default_val, float):
            return float(val_str)
        return val_str

    for arg in optional_args:
        if arg.startswith('--') and '=' in arg:
            key_val = arg[2:].split('=', 1)
            if len(key_val) == 2:
                key, val_str = key_val
                if key in params:
                    params[key] = parse_value(key, val_str)
                else:
                    print(f"[WARNING] Unknown parameter '{key}' was provided.")
            else:
                print(f"[WARNING] Could not parse '{arg}' as key=value.")
        else:
            print(f"[WARNING] Ignoring unrecognized argument '{arg}'.")

    domain_name = problem_name.split("_instance")[0]
    module_path = f'./{domain_name}/PDDL_tranlation.py'
    module_name = 'PDDL_tranlation'
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    pddl_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pddl_module)

    success = beam_search(problem_name, problem_dir, pddl_module, params["beam_width"], params)

    if success:
        print("Goal state found.")


if __name__ == "__main__":
    main()
