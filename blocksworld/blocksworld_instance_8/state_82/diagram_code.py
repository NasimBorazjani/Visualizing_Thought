import matplotlib.pyplot as plt
import matplotlib.patches as patches

# Create a new figure and axis
fig, ax = plt.subplots(figsize=(10, 6))

# Define colors for statuses
colors = {'clear': 'green', 'not clear': 'red'}

# Define block positions and sizes
block_width, block_height = 1, 0.5
table_height = 0.3
hand_radius = 0.25

# Draw the table
table = patches.Rectangle((0, 0), 6, table_height, linewidth=1, edgecolor='black', facecolor='lightgray')
ax.add_patch(table)

# Draw the blocks
blocks = {
    'c': (3, table_height, 'not clear'),  # on table
}

for block, (x, y, status) in blocks.items():
    rect = patches.Rectangle((x, y), block_width, block_height, linewidth=1,
                             edgecolor='black', facecolor=colors[status])
    ax.add_patch(rect)
    ax.text(x + block_width / 2, y + block_height / 2, f'{block}\n{status}',
            horizontalalignment='center', verticalalignment='center', fontsize=9, color='white')

# Draw block D on block C
block_d_x = 3
block_d_y = table_height + block_height
rect_d = patches.Rectangle((block_d_x, block_d_y), block_width, block_height, linewidth=1,
                           edgecolor='black', facecolor=colors['not clear'])
ax.add_patch(rect_d)
ax.text(block_d_x + block_width / 2, block_d_y + block_height / 2, 'd\nnot clear',
        horizontalalignment='center', verticalalignment='center', fontsize=9, color='white')

# Draw block B on block D
block_b_x = 3
block_b_y = table_height + 2 * block_height
rect_b = patches.Rectangle((block_b_x, block_b_y), block_width, block_height, linewidth=1,
                           edgecolor='black', facecolor=colors['clear'])
ax.add_patch(rect_b)
ax.text(block_b_x + block_width / 2, block_b_y + block_height / 2, 'b\nclear',
        horizontalalignment='center', verticalalignment='center', fontsize=9, color='white')

# Draw the hand holding block A
hand_x = 5
hand_y = table_height + 3 * block_height + hand_radius * 2
hand = patches.Circle((hand_x, hand_y), hand_radius,
                      linewidth=1, edgecolor='black', facecolor='blue')
ax.add_patch(hand)
ax.text(hand_x, hand_y, 'hand\nholding a',
        horizontalalignment='center', verticalalignment='center', fontsize=9, color='white')

# Draw block A in the hand
block_a_x = hand_x - block_width / 2
block_a_y = hand_y - block_height / 2
rect_a = patches.Rectangle((block_a_x, block_a_y), block_width, block_height, linewidth=1,
                           edgecolor='black', facecolor=colors['not clear'])
ax.add_patch(rect_a)
ax.text(block_a_x + block_width / 2, block_a_y + block_height / 2, 'a\nnot clear',
        horizontalalignment='center', verticalalignment='center', fontsize=9, color='white')

# Create a legend
legend_patches = [
    patches.Patch(color='green', label='Clear'),
    patches.Patch(color='red', label='Not Clear')
]
plt.legend(handles=legend_patches, loc='upper right', bbox_to_anchor=(1.1, 1))

# Set limits and aspect
ax.set_xlim(-1, 7)
ax.set_ylim(-0.5, 4)
ax.set_aspect('equal')
ax.axis('off')

# Save the figure
plt.savefig('<PATH_REMOVED>', bbox_inches='tight')
plt.show()